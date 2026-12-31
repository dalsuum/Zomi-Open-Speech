"""Local Tedim dictionary. Seed glosses adapted from dalsuum/zolai-dictionary.
MIT License

Copyright (c) 2026 dalsuum

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

"""
import re
import unicodedata
from fastapi import HTTPException

SOURCES = {
    "zolai": ("Zolai Dictionary", "https://github.com/dalsuum/zolai-dictionary"),
    "dinner": ("Lexnary", "https://lexnary.com/dictionary/zomi/dinner"),
    "lunch": ("Lexnary", "https://lexnary.com/dictionary/zomi/lunch"),
    "breakfast": ("Zam Khat Kham", "https://zamkhatkham.wordpress.com/2013/05/06/nute-i-pahtawi-hi/"),
}

SEED = [
    ["dinner / supper / evening meal","ညစာ / ညနေစာ","nitak an","dinner"],
    ["lunch / midday meal","နေ့လယ်စာ / နေ့ခင်းစာ","sun an","lunch"],
    ["breakfast","မနက်စာ / နံနက်စာ","zingtung an / zing-an","breakfast"],
    ["I / me","ငါ / ကျွန်တော်","Kei","zolai"],
    ["You","သင် / နင်","Nang","zolai"],
    ["He / She / It","သူ / သူမ / ၎င်း","Amah","zolai"],
    ["We / us","ကျွန်တော်တို့ / ငါတို့","Eite","zolai"],
    ["You all","သင်တို့ / နင်တို့","Note","zolai"],
    ["They / them","သူတို့","Amaute","zolai"],
    ["Good / beautiful","ကောင်းသော / လှသော","Hoih","zolai"],
    ["Tall / high","မြင့်သော / ရှည်သော","San","zolai"],
    ["Wise / intelligent","ဉာဏ်ကောင်းသော / ထက်မြက်သော","Pil","zolai"],
    ["Wealthy / rich","ချမ်းသာသော","Hau","zolai"],
    ["Famous / distinguished","နာမည်ကျော်သော / ထင်ရှားသော","Thang","zolai"],
    ["Happy / joyful","ပျော်ရွှင်သော / ဝမ်းမြောက်သော","Lungdam","zolai"],
    ["To go","သွားသည်","Pai","zolai"],
    ["To have / possess","ရှိသည် / ပိုင်သည်","Nei","zolai"],
    ["To sing","သီချင်းဆိုသည်","Sa","zolai"],
    ["To read / study","ဖတ်သည် / လေ့လာသည်","Sim","zolai"],
    ["To love","ချစ်သည် / မြတ်နိုးသည်","It","zolai"],
    ["To know / be able","သိသည် / တတ်သည်","Theih","zolai"],
    ["To laugh","ရယ်သည်","Nui","zolai"],
    ["To be / exist / stay","ရှိသည် / နေသည်","Om","zolai"],
    ["To stand / shine","ရပ်သည် / တောက်ပသည်","Taang","zolai"],
    ["To shoot / weep","ပစ်သည် / ငိုသည်","Kap","zolai"],
    ["To receive / drink","လက်ခံသည် / သောက်သည်","Dawn","zolai"],
    ["House / home","အိမ်","Inn","zolai"],
    ["Book","စာအုပ်","Laibu","zolai"],
    ["Water","ရေ","Tui","zolai"],
    ["Food / rice","ထမင်း / အစာ","An","zolai"],
    ["Mother","မိခင် / အမေ","Nu","zolai"],
    ["Father","ဖခင် / အဖေ","Pa","zolai"],
    ["God","ဘုရားသခင်","Pasian","zolai"],
    ["Land / country","မြေ / နိုင်ငံ","Gam","zolai"],
    ["Song","သီချင်း","La","zolai"],
    ["Sun / day","နေ / နေ့","Ni","zolai"],
    ["Cloth / clothing","အထည် / အဝတ်","Puan","zolai"],
    ["Festival / celebration","ပွဲတော် / အခမ်းအနား","Pawi","zolai"],
    ["One","တစ် / ၁","Khat","zolai"],
    ["Two","နှစ် / ၂","Nih","zolai"],
    ["Three","သုံး / ၃","Thum","zolai"],
    ["Four","လေး / ၄","Li","zolai"],
    ["Five","ငါး / ၅","Nga","zolai"],
    ["Six","ခြောက် / ၆","Guk","zolai"],
    ["Seven","ခုနစ် / ၇","Sagih","zolai"],
    ["Eight","ရှစ် / ၈","Giat","zolai"],
    ["Nine","ကိုး / ၉","Kua","zolai"],
    ["Ten","ဆယ် (၁၀)","Sawm","zolai"],
    ["Night / tonight","ည / ညဉ့်","Zan","zolai"],
    ["Soon / shortly","မကြာမီ","Baih","zolai"],
    ["Morning","နံနက် / မနက်","Zing","zolai"],
    ["And / together with","နှင့် / လည်း","Leh","zolai"],
    ["But / although","သို့သော် / သော်လည်း","Napi","zolai"],
    ["Inside / within","အတွင်း / ထဲမှာ","Sungah","zolai"],
    ["Near / beside / toward","အနား / ဘေး / ဆီ","Kiangah","zolai"],
]


def normalize(text):
    return " ".join(unicodedata.normalize("NFC",text).casefold().replace("\u200b","").split()).strip(" .?!။၊‘’“”\"'")


def index(c, uid, fields):
    aliases = {normalize(s) for field in fields for s in field.split("/")}
    aliases.update(s[3:] for s in list(aliases) if s.startswith("to "))
    c.execute("DELETE FROM guide_terms WHERE entry=?", (uid,))
    c.executemany("INSERT INTO guide_terms VALUES(?,?)", [(a,uid) for a in aliases if a])


def initialize(c):
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='guide_words'").fetchone():
        return
    c.execute("""CREATE TABLE guide_words(id INTEGER PRIMARY KEY AUTOINCREMENT,
        en TEXT, my TEXT, tedim TEXT, source TEXT, version INTEGER DEFAULT 1)""")
    c.execute("CREATE TABLE guide_terms(term TEXT, entry INTEGER REFERENCES guide_words(id) ON DELETE CASCADE, PRIMARY KEY(term,entry))")
    for en,my,tedim,source in SEED:
        uid = c.execute("INSERT INTO guide_words(en,my,tedim,source) VALUES(?,?,?,?)",(en,my,tedim,source)).lastrowid
        index(c,uid,(en,my,tedim))


def change(c,data):
    uid,version = data.get("id"),data.get("version")
    if uid is not None and (type(uid) is not int or type(version) is not int or not 0<uid<2**63 or not 0<version<2**63):
        raise HTTPException(400,"input")
    if data.get("remove") is True:
        if not c.execute("DELETE FROM guide_words WHERE id=? AND version=?",(uid,version)).rowcount:
            raise HTTPException(409,"wordChanged")
        return uid
    fields = [data.get(k,"") for k in ("en","my","tedim")]
    if any(not isinstance(v,str) or len(v)>120 for v in fields):
        raise HTTPException(400,"input")
    fields = [v.strip() for v in fields]
    en,my,tedim = fields
    if not tedim or not (en or my) or any(not normalize(s) for v in fields if v for s in v.split("/")):
        raise HTTPException(400,"input")
    if uid is None:
        uid = c.execute("INSERT INTO guide_words(en,my,tedim,source) VALUES(?,?,?,'team')",fields).lastrowid
    elif not c.execute("UPDATE guide_words SET en=?,my=?,tedim=?,source='team',reports=0,version=version+1 WHERE id=? AND version=?",
                       (*fields,uid,version)).rowcount:
        raise HTTPException(409,"wordChanged")
    index(c,uid,fields)
    return uid


LANG = r"(?:teddim|tediim|tedim|tiddim|zomi|zopau|zolai|တီးတိန်|တီတိန်|ဇိုမီး)(?: chin)?"
PATTERNS = [
    r"(?:(?:please )?(?:how (?:do i |do you |can i |can you |to )?say|translate|what is|what's|what is the word for) )?(.+?) (?:in|into|to) "+LANG+r"(?: language)?(?: please)?",
    r"(?:what does |what is the meaning of )(.+?)(?: mean)?(?: in (?:english|burmese|myanmar))?",
    r"(?:translate )?(.+?) (?:in|into|to) (?:english|burmese|myanmar)",
    r"(.+?)\s*(?:ကို|က)?\s*"+LANG+r"\s*(?:လို|စကားနဲ့)\s*(?:ဘယ်လို(?:ပြော|ခေါ်)(?:လဲ|ရမလဲ|သလဲ)|ဘာသာပြန်(?:ပေးပါ)?)?",
    LANG+r"\s*လို\s*(.+?)\s*(?:ကို)?ဘယ်လို(?:ပြော|ခေါ်)(?:လဲ|ရမလဲ|သလဲ)",
    r"(.+?)\s*(?:ဆိုတာဘာလဲ|အဓိပ္ပာယ်|ဆိုတာ ဘာလဲ)",
]


def lookup(c,q,lang):
    text = normalize(q)
    for pattern in PATTERNS:
        match = re.fullmatch(pattern,text)
        if match:
            text = normalize(match[1])
            break
    else:
        if len(text)<3 or text in {"hi","hello","chin","zomi","tedim","festival","language"}:
            return None
    rows = c.execute("""SELECT w.* FROM guide_terms t JOIN guide_words w ON w.id=t.entry
                        WHERE t.term=? ORDER BY w.id LIMIT 4""",(text,)).fetchall()
    if not rows:
        return None
    lines,links = [],[]
    for row in rows:
        gloss = [row["my"],row["en"]] if lang=="my" else [row["en"],row["my"]]
        lines.append(row["tedim"]+" — "+" · ".join(v for v in gloss if v))
        source = SOURCES.get(row["source"]) or ("Team dictionary #"+str(row["id"]), "/api/culture/word/"+str(row["id"]))
        if source and source not in links:
            links.append(source)
    return {"words":[[r["id"],r["version"]] for r in rows],"topic":"dictionary","engine":"dictionary","answer":"\n".join(lines),"sources":links}
