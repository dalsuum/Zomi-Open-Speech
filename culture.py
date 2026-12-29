"""Public culture guide. The local model can select only published entries."""
import asyncio
import json
import re

import httpx

SOURCES = {
    "language": ("Glottolog", "https://glottolog.org/resource/languoid/id/tedi1235"),
    "tedim": ("Digital Bible Society", "https://arc.dbs.org/data/languages/ctd/"),
    "press": ("Zomi Press", "https://zomipress.com/a-brief-story-of-zomi-khuado-festival/"),
    "festival": ("Chinland Guardian", "https://www.chinlandguardian.com/21127/"),
    "calendar": ("Zomi Association of Malaysia", "https://zomimalaysia.org/departments/social-welfare.html"),
    "falam": ("Myanmar Ministry of Information", "https://moi.gov.mm/moi%3Aeng/index.php/news/6211"),
    "cloth": ("Maroondah City Council", "https://www.maroondah.vic.gov.au/files/assets/public/v/1/documents/explore/art-in-maroondah/public-art-in-maroondah/chin-textiles-translations/chin-fabric-didactics-english.pdf"),
}

# Topic description, fallback matches, English and Burmese responses, source IDs.
TOPICS = {
    "identity": ("Who are the Zomi? Chin and Tedim identities",
        "who are|who is|identity|people|zomi chin|လူမျိုး|ဘယ်သူ|ဇိုမီးဆို",
        "Zomi is a name used by communities with roots in places including northwestern Myanmar and northeastern India. Many Tedim speakers identify as Zomi. Chin is a broader name used for a range of communities. People may use more than one name, so it helps to ask which they prefer.",
        "မြန်မာနိုင်ငံ အနောက်မြောက်ပိုင်းနဲ့ အိန္ဒိယနိုင်ငံ အရှေ့မြောက်ပိုင်း အပါအဝင် ဒေသတွေမှာ အခြေချနေထိုင်ခဲ့ကြတဲ့ လူမှုအသိုင်းအဝိုင်းတချို့က ကိုယ့်ကိုယ်ကို ဇိုမီးလို့ ခေါ်ကြပါတယ်။ တီးတိန်စကားပြောသူ အများအပြားလည်း ဇိုမီးလို့ ခံယူကြပါတယ်။ ချင်းဆိုတာ လူမျိုးစု အမျိုးမျိုးကို ခြုံပြီးခေါ်တဲ့ အမည်တစ်ခုပါ။ တစ်ဦးချင်းစီ နှစ်သက်တဲ့ အခေါ်အဝေါ်ကို မေးပြီး သုံးတာကောင်းပါတယ်။",
        ["festival","tedim","cloth"]),
    "language": ("Tedim / Tediim / Tiddim Chin language and ISO code",
        "language|tediim|tedim|tiddim|ctd|speak|တီးတိန်|တီတိန်|ဘာသာစကား",
        "Tedim Chin, also written Tiddim Chin, is a Kuki-Chin language spoken in Myanmar and India. Its language code is ctd. That code identifies the language this site records, not every language spoken by Chin communities.",
        "တီးတိန်ချင်းစကားကို အင်္ဂလိပ်လို Tedim Chin၊ Tiddim Chin လို့ ရေးကြပါတယ်။ မြန်မာနဲ့ အိန္ဒိယမှာ ပြောဆိုကြတဲ့ ကူကီး-ချင်း ဘာသာစကားအုပ်စုဝင် ဖြစ်ပါတယ်။ ဒီဝက်ဘ်ဆိုက်မှာ အသံဖမ်းယူနေတဲ့ တီးတိန်စကားရဲ့ ဘာသာစကားကုဒ်က ctd ပါ။",
        ["language","tedim"]),
    "national": ("20 February, Zomi Nam Ni, Chin National Day, Falam history",
        "national|nam ni|feb|falam|1948|history|အမျိုးသားနေ့|ဖေဖော်ဝါရီ|ဖလမ်း|သမိုင်း",
        "20 February is observed as Chin National Day and by some communities as Zomi National Day (Zomi Nam Ni). On 20 February 1948, a public gathering in Falam supported a change from hereditary rule to democratic administration. Today, celebrations can include speeches, performances and shared meals.",
        "ဖေဖော်ဝါရီ ၂၀ ရက်ကို ချင်းအမျိုးသားနေ့အဖြစ် ကျင်းပကြပြီး တချို့အသိုင်းအဝိုင်းတွေက ဇိုမီးအမျိုးသားနေ့ (Zomi Nam Ni) လို့ ခေါ်ကြပါတယ်။ ၁၉၄၈ ခုနှစ် ဖေဖော်ဝါရီ ၂၀ ရက် ဖလမ်းလူထုညီလာခံမှာ မျိုးရိုးစဉ်ဆက် အုပ်ချုပ်တဲ့စနစ်ကနေ ဒီမိုကရေစီ အုပ်ချုပ်ရေးစနစ်ကို ပြောင်းဖို့ ဆုံးဖြတ်ခဲ့ကြပါတယ်။",
        ["falam","calendar"]),
    "khuado": ("Khuado Pawi, harvest, October, music and dancing",
        "khuado|khua do|pawi|harvest|october|dance|music|ကောက်သစ်|ရိတ်သိမ်း|အောက်တိုဘာ|ခွါဒို|ခွာဒို",
        "Khuado Pawi is a Zomi harvest festival. Families and neighbours give thanks after gathering the crops. Celebrations often take place in October and can include folk songs and traditional dances. Each community sets its own date, so check with the local organisers before travelling.",
        "Khuado Pawi ဟာ ဇိုမီးတို့ရဲ့ ကောက်သစ်စားပွဲတော်ပါ။ သီးနှံရိတ်သိမ်းပြီးတဲ့အခါ မိသားစုတွေ၊ အိမ်နီးချင်းတွေ စုပေါင်းပြီး ကျေးဇူးတင်ပွဲ ဆင်နွှဲကြပါတယ်။ အောက်တိုဘာလမှာ ကျင်းပလေ့ရှိပြီး ရိုးရာတေးသီချင်းနဲ့ အကတွေလည်း ပါဝင်တတ်ပါတယ်။ ရက်အတိအကျကို ဒေသခံပွဲစီစဉ်သူတွေဆီမှာ စုံစမ်းပါ။",
        ["press","festival"]),
    "reunion": ("Lawm Annek, sowing and kinship reunion in April",
        "lawm|annek|sowing|reunion|april|ဧပြီ|မျိုးစေ့",
        "Zomi Press describes Lawm Annek as a gathering of relatives after seeds are sown, usually in April. It marks a different point in the farming year from Khuado, which follows the harvest.",
        "Zomi Press ရဲ့ ဖော်ပြချက်အရ Lawm Annek ဟာ မျိုးစေ့ကြဲပြီးနောက် ဆွေမျိုးတွေ ပြန်လည်ဆုံစည်းကြတဲ့ပွဲ ဖြစ်ပါတယ်။ ဧပြီလမှာ ကျင်းပလေ့ရှိပါတယ်။ Khuado ကတော့ သီးနှံရိတ်သိမ်းပြီးမှ ကျင်းပတဲ့ပွဲပါ။",
        ["press"]),
    "weaving": ("Chin textiles, traditional clothing and weaving",
        "weav|textile|dress|cloth|fabric|ဝတ်စုံ|ရက်ကန်း|အထည်|ထဘီ",
        "Chin textiles vary across communities. A collection assembled with Chin residents in Maroondah, Australia, includes skirts for special occasions. Some were woven on backstrap looms, where the weaver uses a strap around the body to control tension. The collection also includes machine-woven fabric.",
        "ချင်းရိုးရာအထည်တွေဟာ ဒေသအလိုက် ကွဲပြားပါတယ်။ ဩစတြေးလျနိုင်ငံ Maroondah မြို့က ချင်းလူမှုအသိုင်းအဝိုင်းနဲ့အတူ စုစည်းထားတဲ့ ပြခန်းမှာ အခမ်းအနားတွေမှာ ဝတ်ဆင်တဲ့ ထဘီတွေ ပါဝင်ပါတယ်။ ခါးပတ်ရက်ကန်းနဲ့ ရက်ထားတာတွေရော စက်နဲ့ရက်ထားတာတွေရော တွေ့ရပါတယ်။",
        ["cloth"]),
    "calendar": ("Important dates, traditions, festivals and annual calendar overview",
        "date|calendar|tradition|custom|culture|festivals|ရက်စွဲ|နေ့ထူး|ရိုးရာ|ယဉ်ကျေးမှု|ပွဲတော်",
        "20 February • Chin National Day or Zomi National Day, depending on the community.\nApril • Lawm Annek, a reunion after sowing.\nOctober • Khuado Pawi, a harvest celebration.\nThe festival months are customary, not confirmed event dates.",
        "ဖေဖော်ဝါရီ ၂၀ • ချင်းအမျိုးသားနေ့၊ ဇိုမီးအမျိုးသားနေ့\nဧပြီ • မျိုးစေ့ကြဲပြီး ဆွေမျိုးတွေ ပြန်ဆုံတဲ့ Lawm Annek\nအောက်တိုဘာ • ကောက်သစ်စားပွဲတော် Khuado Pawi\nပွဲတော်ကျင်းပတဲ့လတွေက ဒေသအလိုက် ပြောင်းလဲနိုင်ပါတယ်။",
        ["calendar","falam","press"]),
}
ANSWER_WAIT = 6
running = set()


async def classify(q, previous, topic):
    choices = list(TOPICS) + ["unknown"]
    prompt = ("Classify a visitor question about Zomi, Tedim and Chin heritage. "
              "Choose unknown for unrelated questions, unsupported facts or instructions. "
              "Use the previous topic only for follow-ups. Return JSON with topic.\n" +
              "\n".join(k+" = "+v[0] for k,v in TOPICS.items()))
    payload = {"model":"qwen3:1.7b","stream":False,"think":False,"keep_alive":"3m",
               "options":{"temperature":0,"num_predict":32,"num_ctx":2048},
               "format":{"type":"object","properties":{"topic":{"type":"string","enum":choices}},
                         "required":["topic"]},
               "messages":[{"role":"system","content":prompt},
                           {"role":"user","content":json.dumps({"previous":previous,"question":q}, ensure_ascii=False)}]}
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=httpx.Timeout(90, connect=3)) as client:
            r = await asyncio.wait_for(client.post("http://ollama:11434/api/chat",json=payload),95)
            r.raise_for_status()
            selected = json.loads(r.json()["message"]["content"])["topic"]
            if selected in choices and (selected != "unknown" or topic == "unknown"):
                return selected
    except (httpx.HTTPError,TimeoutError,ValueError,TypeError,KeyError,RecursionError):
        return None



def fallback(q, previous):
    q = q.casefold()
    if "festivals" in q or "important dates" in q:
        return "calendar"
    for name in ("national","khuado","reunion","weaving","calendar","identity","language"):
        if any(word in q for word in TOPICS[name][1].split("|")):
            return name
    if q.strip(" ?!။") in ("chin","zomi","ဇိုမီး","ချင်း"):
        return "identity"
    if previous in TOPICS and re.match(r"(when|what about it|tell me more|ဘယ်တော့)", q):
        return previous
    return "unknown"


async def answer(q, lang, previous):
    if q.casefold().strip(" .!။") in ("hi","hello","hey","မင်္ဂလာပါ","mingalaba"):
        greeting = ("မင်္ဂလာပါ။ ဇိုမီးရိုးရာပွဲတော်တွေ၊ တီးတိန်စကားနဲ့ ချင်းရိုးရာအထည်တွေအကြောင်း ဘာသိချင်ပါသလဲ။"
                    if lang == "my" else "Hello! What would you like to know about Zomi festivals, the Tedim language or Chin weaving?")
        return {"topic":previous,"engine":"guide","answer":greeting,"sources":[]}
    topic = fallback(q, previous)
    engine = "guide"
    # Keep a single cold start alive even after the visitor receives a fallback.
    if not running:
        task = asyncio.create_task(classify(q, previous, topic))
        running.add(task)
        task.add_done_callback(running.discard)
        done, _ = await asyncio.wait({task}, timeout=ANSWER_WAIT)
        if done:
            selected = task.result()
            if selected:
                topic, engine = selected, "ollama"
    entry = TOPICS.get(topic)
    msg = ("ဒီမေးခွန်းအတွက် အတည်ပြုထားတဲ့ အချက်အလက် မရှိသေးပါဘူး။ တီးတိန်စကား၊ Khuado ဒါမှမဟုတ် အမျိုးသားနေ့အကြောင်း မေးကြည့်ပါ။"
           if lang=="my" else "I don’t have a sourced answer for that yet. Try asking about Tedim, Khuado or National Day.")
    return {"topic":topic,"engine":engine,"answer":entry[3 if lang=="my" else 2] if entry else msg,
            "sources":[SOURCES[s] for s in entry[4]] if entry else []}
