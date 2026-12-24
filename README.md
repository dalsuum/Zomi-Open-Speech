# Zomi-Open-Speech

## Tedim Voice Studio v0.1

တီတိန် ဇိုမီး (Tedim / Tiddim Chin, ctd) အသံသွင်း၊ စာပြန်စစ်ပြီး STT နဲ့ TTS အတွက် ဒေတာထုတ်ပေးတဲ့ ကိုယ်ပိုင်စက်သုံး အက်ပ်ပါ။

**[မြန်မာလို တပ်ဆင်နည်း၊ သုံးနည်းနဲ့ GPU လေ့ကျင့်နည်း အပြည့်အစုံ](Tedim-Voice-Guide-MM.md)**

[Source code နဲ့ လမ်းညွှန်ကို ZIP အဖြစ် ဒေါင်းလုဒ်လုပ်ရန်](https://github.com/dalsuum/Zomi-Open-Speech/archive/refs/heads/main.zip)

1. Windows 11 မှာ Python 3.12 နဲ့ FFmpeg ထည့်ပါ။
2. ZIP ဖြည်ပြီး `Start-Windows.cmd` ကို နှစ်ချက်နှိပ်ပါ။ ပထမဆုံးတစ်ကြိမ်မှာ အင်တာနက်လိုပါတယ်။
3. [Studio ကိုဖွင့်ပါ](http://127.0.0.1:8765)။ မိမိပိုင် အသံအတိုတစ်ခုနဲ့ စမ်းပါ။ အသံနဲ့ စာသားကို စစ်ပါ။
4. အများသုံးခွင့် အပြည့်ရပြီး အတည်ပြုထားတဲ့ဖိုင်တွေအတွက်သာ STT သို့မဟုတ် TTS ZIP ထုတ်ပါ။
5. GPU၊ RunPod နဲ့ Hugging Face သုံးပုံကို လမ်းညွှန်ရဲ့ အပိုင်း ၅ မှ ၁၀ မှာ ကြည့်ပါ။

ဒေတာကို ပုံမှန်အားဖြင့် Windows user ဖိုလ်ဒါအောက်က `TedimVoiceData` မှာ သိမ်းပါတယ်။ အက်ပ်ကို အင်တာနက်ပေါ် တိုက်ရိုက် ဖွင့်မထားပါနဲ့။ Cloud ချိတ်ဆက်မှု မသတ်မှတ်ထားရင် အသံဖိုင်တွေ ဒီစက်ပေါ်မှာပဲ ရှိပါမယ်။ အသံနမူနာ၊ model weights နဲ့ API key တွေ မပါပါ။

## Source folders

- `studio.py`, `audio_ops.py`, `web/` — local FastAPI, FFmpeg, SQLite and recording UI
- `gpu/corpus.py` — offline export validation and Piper manifest
- `gpu/train_stt.py`, `gpu/train_tts.sh` — experimental training recipes
- `gpu/recognizer.py`, `gpu/asr_api.py`, `gpu/runpod_worker.py` — trained STT inference adapters
- `tests/` — CPU and mocked adapter checks
- `LICENSE` — MIT for this original starter code and documentation
