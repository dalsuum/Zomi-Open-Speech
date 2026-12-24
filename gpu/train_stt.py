"""Small transparent Tedim CTC baseline, batch size 1 plus gradient accumulation.
No automatic uploads, no tracking, no checkpoints from untrusted pickle files.
"""
import argparse
import json
import random
import wave
from pathlib import Path

import jiwer
import numpy as np
import torch
from transformers import (Wav2Vec2CTCTokenizer, Wav2Vec2FeatureExtractor,
                          Wav2Vec2ForCTC, Wav2Vec2Processor)

from corpus import load

BASE = "facebook/wav2vec2-xls-r-300m"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--epochs", type=int, default=3)
    p.add_argument("--accum", type=int, default=8)
    p.add_argument("--lr", type=float, default=2e-5)
    p.add_argument("--score-test", action="store_true", help="Use only after all choices are final")
    args = p.parse_args()
    if args.epochs < 1 or args.accum < 1 or args.lr <= 0:
        p.error("Positive epochs, accumulation steps, and learning rate required")
    data = load(args.dataset, "stt")
    if not data["train"] or not data["validation"] or (args.score_test and not data["test"]):
        p.error("Supply separate training and validation speakers, and a held-out speaker for --score-test")
    if args.out.resolve().is_relative_to(args.dataset.resolve()) or args.out.exists():
        p.error("Choose a new output folder outside the release dataset")
    charset = set("".join(row[1] for row in data["train"])) - {" "}
    vocab = {char: i for i, char in enumerate(["[PAD]", "[UNK]", "|"] + sorted(charset))}
    for row in data["validation"]:
        missing = set(row[1]) - charset - {" "}
        if missing:
            p.error("Uncovered characters in validation. Review normalization or collect more independent training text: " + str(sorted(missing)))
    random.seed(41)
    torch.manual_seed(41)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print("Device", device, "| Training a new CTC head. Initial predictions will be poor.")
    args.out.mkdir(parents=True)
    vpath = args.out / "vocab.json"
    vpath.write_text(json.dumps(vocab, ensure_ascii=False), encoding="utf8")
    tokenizer = Wav2Vec2CTCTokenizer(str(vpath), unk_token="[UNK]", pad_token="[PAD]",
                                      bos_token=None, eos_token=None, word_delimiter_token="|")
    proc = Wav2Vec2Processor(feature_extractor=Wav2Vec2FeatureExtractor(
        feature_size=1, sampling_rate=16000, padding_value=0., do_normalize=True,
        return_attention_mask=True), tokenizer=tokenizer)
    model = Wav2Vec2ForCTC.from_pretrained(
        BASE, pad_token_id=tokenizer.pad_token_id, vocab_size=len(tokenizer),
        ctc_loss_reduction="mean", mask_time_prob=0.0, ignore_mismatched_sizes=True)
    model.freeze_feature_encoder()
    model.gradient_checkpointing_enable()
    model.to(device)
    opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=args.lr)

    def features(path):
        with wave.open(str(path), "rb") as w:
            a = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.
        return proc(a, sampling_rate=16000, return_tensors="pt", return_attention_mask=True).to(device)

    @torch.inference_mode()
    def score(rows):
        model.eval()
        refs, hyps = [], []
        for path, text, *_ in rows:
            pred = model(**features(path)).logits.argmax(-1).cpu()
            hyps.append(proc.batch_decode(pred)[0])
            refs.append(text)
        return dict(wer=jiwer.wer(refs, hyps), cer=jiwer.cer(refs, hyps))

    def target(text):
        ids = tokenizer(text, add_special_tokens=False).input_ids
        return ids, len(ids) + sum(a == b for a, b in zip(ids, ids[1:]))

    for path, text, _, frames in data["train"]:
        ids, needed = target(text)
        available = int(model._get_feat_extract_output_lengths(torch.tensor([frames]))[0])
        if tokenizer.unk_token_id in ids or needed > available:
            raise ValueError(f"Check text, character inventory and clip duration: {path.name}")
    best = float("inf")
    report = {"base": BASE, "revision": getattr(model.config, "_commit_hash", None), "seed": 41,
              "lr": args.lr, "accum": args.accum, "validation": []}
    for epoch in range(1, args.epochs+1):
        model.train()
        random.shuffle(data["train"])
        total = 0.
        for idx in range(0, len(data["train"]), args.accum):
            chunk = data["train"][idx:idx+args.accum]
            opt.zero_grad(set_to_none=True)
            for path, text, *_ in chunk:
                labels = torch.tensor([target(text)[0]], device=device)
                loss = model(**features(path), labels=labels).loss
                if not torch.isfinite(loss).item():
                    raise ArithmeticError(f"Non-finite loss at {path.name}")
                total += loss.item()
                (loss/len(chunk)).backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            opt.step()
        metrics = score(data["validation"])
        print(f"Epoch {epoch}, loss={total/len(data['train']):.4f}, validation={metrics}", flush=True)
        report["validation"].append(metrics)
        if metrics["cer"] < best:
            best = metrics["cer"]
            report["best_epoch"] = epoch
            proc.save_pretrained(args.out)
            model.save_pretrained(args.out, safe_serialization=True)
        (args.out/"metrics.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    if args.score_test:
        del model, opt
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        model = Wav2Vec2ForCTC.from_pretrained(args.out, local_files_only=True, use_safetensors=True).to(device)
        report["test"] = score(data["test"])
        print("Held-out test:", report["test"])
        (args.out/"metrics.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print("Saved the best validation-CER model and processor to", args.out)


if __name__ == "__main__":
    main()
