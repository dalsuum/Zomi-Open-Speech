"""Optional local draft generation. Never approves a clip or grants voice consent."""
import argparse
from pathlib import Path
import subprocess
import tempfile


def stamp(ms):
    return "%02d:%02d:%02d,%03d" % (ms//3600000, ms//60000%60, ms//1000%60, ms%1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--model",required=True, type=Path, help="Local CTranslate2 Whisper directory")
    parser.add_argument("--device",choices=["cuda","cpu"],default="cpu")
    parser.add_argument("--diarization",type=Path,help="Optional local pyannote pipeline")
    args=parser.parse_args()
    if not args.model.is_dir() or not args.recording.is_file():
        parser.error("Supply a local model directory and a local recording.")
    from faster_whisper import WhisperModel
    with tempfile.TemporaryDirectory() as tmp:
        wav=Path(tmp)/"input.wav"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-protocol_whitelist","file",
                        "-i",str(args.recording.resolve()),"-vn","-ac","1","-ar","16000",str(wav)],check=True)
        turns=[]
        if args.diarization:
            from pyannote.audio import Pipeline
            pipeline=Pipeline.from_pretrained(str(args.diarization.resolve()))
            result=pipeline(str(wav))
            for turn,label in result.speaker_diarization:
                turns.append((turn.start,turn.end,label))
            del pipeline
        model=WhisperModel(str(args.model.resolve()),device=args.device,
                           compute_type="int8" if args.device=="cpu" else "float16",local_files_only=True)
        segments,_=model.transcribe(str(wav),vad_filter=True,condition_on_previous_text=False)
        with args.output.open("x",encoding="utf-8") as f:
            for n,s in enumerate(segments,1):
                text=" ".join(s.text.split())
                if turns:
                    labels=sorted({label for start,end,label in turns if start<s.end and end>s.start})
                    text="[CHECK "+"/".join(labels)+"] "+text
                f.write(f"{n}\n{stamp(round(1000*s.start))} --> {stamp(round(1000*s.end))}\n{text}\n\n")


if __name__=="__main__":
    main()
