"""Local generation with an optional isolated OpenRouter fallback."""
import asyncio
import os
import json
import re

import httpx
import wiki_refs

SOURCES = {
    "tedimwiki": ("Wikipedia · Tedim language", "https://en.wikipedia.org/wiki/Tedim_language"),
    "townwiki": ("Wikipedia · Tedim", "https://en.wikipedia.org/wiki/Tedim"),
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
    "town": ("Tedim town in Chin State, Myanmar",
        "tedim town|tiddim town|where is tedim|တီးတိန်မြို့|တီတိန်မြို့",
        "Tedim is a town in Chin State, Myanmar. It is the administrative centre of Tedim Township. The name Tedim is also used for a language.",
        "တီးတိန်မြို့ဟာ မြန်မာနိုင်ငံ ချင်းပြည်နယ်မှာ တည်ရှိပြီး တီးတိန်မြို့နယ်ရဲ့ အုပ်ချုပ်ရေးရုံးစိုက်ရာမြို့ ဖြစ်ပါတယ်။ တီးတိန်ဆိုတဲ့ အမည်ကို ဘာသာစကားအတွက်လည်း သုံးပါတယ်။",
        ["townwiki"]),
    "language": ("Tedim / Tediim / Tiddim Chin language and ISO code",
        "language|zopau|tedim pau|tediim|tedim|tiddim|ctd|speak|တီးတိန်|တီတိန်|ဘာသာစကား",
        "Tedim is spoken by many Zomi people in Myanmar and India, including in Chin State and Manipur. You may also see it called Zopau or Tedim Pau. Linguists classify it in the Kuki-Chin group. Glottolog lists it as Tedim Chin (ISO 639-3 code ctd), also spelled Tiddim Chin.",
        "တီးတိန်စကားကို မြန်မာနိုင်ငံ ချင်းပြည်နယ်နဲ့ အိန္ဒိယနိုင်ငံ မဏိပူရ်ပြည်နယ် အပါအဝင် ဒေသအများအပြားက ဇိုမီးတွေ ပြောကြပါတယ်။ Zopau၊ Tedim Pau လို့လည်း ခေါ်ကြပါတယ်။ ဘာသာဗေဒအရ ကူကီး-ချင်း ဘာသာစကားအုပ်စုဝင် ဖြစ်ပါတယ်။ Glottolog မှာ Tedim Chin (ISO 639-3 ကုဒ် ctd) လို့ ဖော်ပြထားပြီး Tiddim Chin လို့လည်း ရေးကြပါတယ်။",
        ["language","tedim","tedimwiki"]),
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
def fallback(q, previous):
    q = q.casefold()
    if "festivals" in q or "important dates" in q:
        return "calendar"
    for name in ("town","national","khuado","reunion","weaving","calendar","identity","language"):
        if any(word in q for word in TOPICS[name][1].split("|")):
            return name
    if q.strip(" ?!။") in ("chin","zomi","ဇိုမီး","ချင်း"):
        return "identity"
    if previous in TOPICS and re.match(r"(when|what about it|tell me more|ဘယ်တော့)", q):
        return previous
    return "unknown"


# Direct phrase requests should not be routed to the language overview.
GREETINGS = ("Tedim greetings", "https://users.elite.net/runner/jennifers/Greetings%20C.htm")
TONGDOT = ("TongDot · Tedim", "https://www.tongdot.com/site/page?view=phrases")
ZOMI_DAILY = ("Zomi Daily · Hau Za Cin", "https://zomidaily.com/ka-nu-hong-hopihna-zokam-hi-hau-za-cin/")
PHRASES = [
    (("iloveyou","hongiting","hongngaiing","ချစ်တယ်","မင်းကိုချစ်တယ်","ငါမင်းကိုချစ်တယ်","နင့်ကိုချစ်တယ်","ချစ်ပါတယ်"),
     "In Tedim, you can say “Hong it ing” or “Hong ngai ing” for “I love you.”",
     "“ချစ်တယ်” ကို တီးတိန်လို “Hong it ing” ဒါမှမဟုတ် “Hong ngai ing” လို့ ပြောနိုင်ပါတယ်။", ZOMI_DAILY),
    (("နေကောင်းလား","နေကောင်းပါသလား","နေကောင်းရဲ့လား","howareyou","nadammaw","nadamhia"),
     "How are you? → Na dam maw? or Na dam hia?\nReply: Ka dam. (I’m well.)",
     "“နေကောင်းလား” ကို တီးတိန်လို “Na dam maw?” ဒါမှမဟုတ် “Na dam hia?” လို့ မေးနိုင်ပါတယ်။\n“နေကောင်းပါတယ်” ဆိုရင် “Ka dam.” လို့ ပြန်ဖြေနိုင်ပါတယ်။", GREETINGS),
    (("နေကောင်းပါတယ်","နေကောင်းတယ်","imfine","imwell","kadam"), "I’m well. → Ka dam.", "နေကောင်းပါတယ် → Ka dam.", GREETINGS),
    (("ကျေးဇူးတင်ပါတယ်","ကျေးဇူးတင်","thankyou","thanks","lungdam"), "Thank you. → Lungdam.", "ကျေးဇူးတင်ပါတယ် → Lungdam.", TONGDOT),
    (("နာမည်ဘယ်လိုခေါ်လဲ","နာမည်ဘယ်လိုခေါ်","နာမည်ဘာလဲ","whatisyourname","whatsyourname"),
     "What is your name? → Na min bang ci ki sam?", "နာမည်ဘယ်လိုခေါ်လဲ → Na min bang ci ki sam?", TONGDOT),
    (("goodmorning","မင်္ဂလာနံနက်ခင်း","မင်္ဂလာမနက်ခင်း","zingpha"),
     "Good morning! → Zingpha!", "မင်္ဂလာနံနက်ခင်းပါ → Zingpha!", GREETINGS),
]


TEDIM_NAME = r"(?:teddim|tediim|tedim|tiddim|zomi|zopau|တီးတိန်|တီတိန်)"
TRANSLATION = re.compile(
    r"\b(?:how (?:to|do \w+|can \w+) say|translate|translation|mean(?:ing)?)\b|ဘယ်လိုပြော|ဘာသာပြန်|အဓိပ္ပာယ်"
    r"|\b(?:in|into|to)\s+" + TEDIM_NAME + r"\b", re.I)


def phrase_key(q):
    text = re.sub(r"""[\s\u200b“”‘’"'?!.,:။၊]""", "", q.casefold())
    # Strip only request wrappers. Matching a substring would mistranslate
    # longer sentences such as "I love you more than yesterday".
    text = re.sub(TEDIM_NAME + r"(?:စကားနဲ့)?", "@", text)
    text = re.sub(r"^(?:please)?(?:(?:how(?:to|doi|doyou|canyou|cani)say|translate|whatdoes|meaningof)|@လို)", "", text)
    text = re.sub(r"(?:in|into|to)@(?:chin|language)?(?:please)?$|(?:mean|inenglish|inburmese)$", "", text)
    text = re.sub(r"(?:ကို)?(?:@လို|@နဲ့|@)?(?:ဘယ်(?:လို|လို့)ပြော(?:ရမလဲ|သလဲ|လဲ)|ဘာသာပြန်(?:ပေးပါ)?|အဓိပ္ပာယ်|ဆိုတာဘာလဲ)?$", "", text)
    return next((aliases[0] for aliases, *_ in PHRASES if text in aliases), None)


def phrase_answer(q, lang):
    key = phrase_key(q)
    for aliases, en, my, source in PHRASES:
        if key == aliases[0]:
            return {"topic":"phrase","engine":"phrase","answer":my if lang=="my" else en,"sources":[source]}
    return None


ANSWER_WAIT = 12
running = set()
ERRORS = (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, IndexError, RecursionError)


def reference(q, lang, previous):
    phrase = phrase_answer(q, lang)
    if phrase:
        return phrase
    if TRANSLATION.search(q):
        return {"topic":"translation","engine":"guide","answer":"","sources":[]}
    refs = wiki_refs.read()
    topic = fallback(q, previous)
    engine = "guide"
    entry = TOPICS.get(topic)
    msg = ("ဒီမေးခွန်းအတွက် အတည်ပြုထားတဲ့ အချက်အလက် မရှိသေးပါဘူး။ တီးတိန်စကား၊ Khuado ဒါမှမဟုတ် အမျိုးသားနေ့အကြောင်း မေးကြည့်ပါ။"
           if lang=="my" else "I don’t have a sourced answer for that yet. Try asking about Tedim, Khuado or National Day.")
    answer_text = entry[3 if lang=="my" else 2] if entry else msg
    pages = refs.get(topic, [])
    sources = [SOURCES[s] for s in entry[4] if not (pages and s.endswith("wiki"))] if entry else []
    for name, rev, terms in pages:
        sources.append(("Wikipedia · " + name, f"https://en.wikipedia.org/w/index.php?oldid={rev}"))
        if topic == "language" and "Latin script" in terms:
            answer_text += (" လက်ရှိမှာ လက်တင်အက္ခရာနဲ့ အဓိက ရေးသားကြပါတယ်။" if lang == "my"
                            else " Today it is usually written in the Latin alphabet.")
    return {"topic":topic,"engine":engine,"answer":answer_text,"sources":sources}


async def local(messages):
    schema = {"type":"object","properties":{"answer":{"type":"string"},
              "confident":{"type":"boolean"}},"required":["answer","confident"]}
    payload = {"model":"qwen3:1.7b","stream":False,"think":False,"keep_alive":"3m",
               "options":{"temperature":0.2,"num_predict":350,"num_ctx":4096},
               "format":schema,"messages":messages}
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=httpx.Timeout(90,connect=3)) as client:
            r = await asyncio.wait_for(client.post("http://ollama:11434/api/chat",json=payload),95)
            r.raise_for_status()
            data = r.json()
            reply = json.loads(data["message"]["content"])
            if data.get("done_reason") == "length" or reply["confident"] is not True:
                return None
            text = reply["answer"]
            if isinstance(text,str) and text.strip() and not re.search(
                    r"i (?:do not|don't|don’t) know|not (?:sure|certain)|မသေချာ|မသိပါ|မရှိသေးပါ",text,re.I):
                return text.strip()
    except ERRORS:
        return None


async def remote(messages):
    try:
        async with httpx.AsyncClient(trust_env=False,timeout=32) as client:
            r = await asyncio.wait_for(client.post("http://guide-relay:8120/answer",
                                                  json={"messages":messages}),34)
            r.raise_for_status()
            text = r.json()["answer"]
            return text.strip() if isinstance(text,str) else None
    except ERRORS:
        return None


async def answer(q, lang, previous, cloud=True, history=None):
    guide = reference(q, lang, previous)
    if guide["engine"] == "phrase":
        return guide
    translation = guide["topic"] == "translation"
    target = "Burmese" if lang == "my" else "English"
    instruction = ("You are Ask Zomi. Answer questions on any subject directly in " + target +
                   ", except when translation into another language is requested. Be concise. "
                   "Respect community names. Never invent translations, dates, citations or live facts. "
                   "You have no live browsing or private records. Admit uncertainty. "
                   "Use the following notes only if relevant. ")
    if translation:
        instruction += ("This is a translation request. Teddim, Tediim and Tiddim refer to the Tedim Chin "
                        "language (ISO 639-3 ctd). Give the translation first. Use that language for "
                        "unspecified translation targets unless the user asks for another language. ")
        q = re.sub(r"\b(?:teddim|tediim|tiddim)\b", "Tedim", q, flags=re.I)
    if guide["sources"]:
        instruction += guide["answer"]
        for name, _, terms in wiki_refs.read().get(guide["topic"], []):
            instruction += f"\nWikipedia index, {name}: " + ", ".join(terms)
    turns = []
    if history:
        turns = [{"role":"user","content":history[0]}, {"role":"assistant","content":history[1]}]
    turns.append({"role":"user","content":q})
    result = None
    engine = "ollama"
    if not running:
        prompt = instruction + " Return JSON with answer and confident. Set confident false when unsure or unable to answer."
        task = asyncio.create_task(local([{"role":"system","content":prompt}] + turns))
        running.add(task)
        task.add_done_callback(running.discard)
        done, _ = await asyncio.wait({task},timeout=ANSWER_WAIT)
        if done:
            result = task.result()
    if translation and result and "[ADDRESS]" in result.upper():
        result = None
    if not result and cloud and os.getenv("ASK_ZOMI_RELAY") == "1":
        engine = "openrouter"
        result = await remote([{"role":"system","content":instruction}] + turns)
    if result and not (translation and "[ADDRESS]" in result.upper()):
        return {**guide,"engine":engine,"answer":result}
    if not guide["sources"]:
        guide["answer"] = ("အခု ယုံကြည်စိတ်ချရတဲ့အဖြေ မရသေးပါဘူး။ ခဏနေ ပြန်မေးကြည့်ပါ။"
                           if lang == "my" else "I couldn’t get a reliable answer. Please try again shortly.")
    return guide
