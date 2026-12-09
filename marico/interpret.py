"""Interpret language without giving a model authority over stock or orders."""

from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata


LOCALES = ("en-IN", "hi-IN", "ta-IN")


def normalize(text):
    text = re.sub(r"\b([ap])\s*\.\s*m\s*\.?", r" \1m ", text, flags=re.I)
    characters = []
    for character in unicodedata.normalize("NFKC", text).casefold():
        if character.isdecimal():
            characters.append(str(unicodedata.decimal(character)))
        elif unicodedata.category(character)[0] in "LM" or character in ".:-":
            characters.append(character)
        else:
            characters.append(" ")
    text = "".join(characters)
    text = re.sub(r"(?<!\d)[.:-]|[.:-](?!\d)", " ", text)
    return " ".join(re.sub(r"(?<=\d)(?=[a-z])", " ", text).split())


def contains(text, phrase):
    return f" {normalize(phrase)} " in f" {text} "


def any_phrase(text, phrases):
    return any(contains(text, phrase) for phrase in phrases)


AFFIRM = {
    "yes", "yep", "yeah", "sure", "correct", "that's correct", "that is correct",
    "yes please", "yes that is correct", "yes that s correct", "yes correct",
    "go ahead", "please go ahead", "yes go ahead", "confirm", "yes confirm", "confirm it",
    "confirmed", "please confirm", "please confirm the order", "confirm the order",
    "place the order", "yes place the order", "yes please place it", "place it",
    "yes go ahead and place the order",
    "haan", "han", "ha", "haan ji", "han ji", "ji haan", "ha ji", "ji boliye",
    "haan boliye", "haan confirm kar dijiye", "haan confirm kijiye", "haan confirm kar do",
    "haan order laga dijiye", "haan order place kar dijiye", "order kar dijiye",
    "confirm kar dijiye", "confirm kar do", "ji confirm kar dijiye", "bilkul confirm kijiye",
    "हाँ", "हां", "हाँ जी", "हां जी", "जी हाँ", "जी हां", "हाँ बताइए", "हां बताइए",
    "हा", "हाँ बिल्कुल", "हां बिल्कुल", "हा बिल्कुल",
    "हाँ कन्फर्म कर दीजिए", "हां कन्फर्म कर दीजिए", "हाँ confirm कर दीजिए",
    "हां confirm कर दीजिए", "हां कर दीजिए", "हाँ कर दीजिए", "हाँ कन्फर्म कीजिए",
    "हाँ ऑर्डर कर दीजिए", "हां ऑर्डर कर दीजिए", "हाँ लगा दीजिए", "जी कन्फर्म कर दीजिए",
    "ஆம்", "ஆமாம்", "சரி", "ஆம் உறுதி செய்யுங்கள்", "ஆம் உருதி செய்யுங்கள்",
    "ஆர்டர் செய்யுங்கள்", "aama", "aamam", "sari",
}
AFFIRM = {normalize(text) for text in AFFIRM}
ORDER_CONFIRMATIONS = AFFIRM - {
    "correct", "that s correct", "that is correct", "confirmed", "confirm",
    "ji boliye", "haan boliye", "हाँ बताइए", "हां बताइए", "சரி", "sari",
}
IDENTITY_ONLY = {
    "speaking", "yes speaking", "yes i handle orders", "i handle orders", "yes i do",
    "ji bol raha hoon", "haan bol raha hoon", "हाँ मैं ऑर्डर संभालता हूँ", "हां मैं ऑर्डर संभालता हूं",
    "ஆமாம் ஆர்டர் செய்வது நான்தான்", "ஆமாம் ஆர்டா செய்வது நான்தான்", "ஆமாம் ஆர்டா செய்வது நந்தான்",
}
PERMISSION_ONLY = {
    "yes now is fine", "go ahead please", "now is fine", "हाँ अभी बात कर सकते हैं",
    "हां अभी बात कर सकते हैं", "हा अभी बात कर सकते हैं", "ஆமாம் இப்போது பேசலாம்",
}
ACKNOWLEDGEMENT = {"okay", "ok", "alright", "theek hai", "thik hai", "ठीक है", "சரி"}
DECLINE = (
    "not interested", "no thanks", "no thank you", "not today", "nothing today",
    "no order", "don't need anything", "do not need anything", "stocked up",
    "have enough stock", "stock is full", "no need", "nahi chahiye", "abhi nahi",
    "नहीं चाहिए", "अभी नहीं", "स्टॉक है", "வேண்டாம்", "no livon", "no add on", "skip the add on",
)
OPTOUT = (
    "do not call", "don't call", "stop calling", "never call", "no more calls", "remove my number",
    "call mat karna", "dobara call mat", "phone mat karna", "फिर कॉल मत", "कॉल मत करना", "never ring me again",
    "மீண்டும் அழைக்க வேண்டாம்", "அழைக்காதீர்கள்",
    "stop sales calls", "stop the sales calls", "no more sales calls", "stop marketing calls",
    "unsubscribe from sales calls", "opt out of sales calls", "don't call me for sales",
)
WRONG = (
    "wrong number", "wrong shop", "wrong retailer", "you have the wrong number", "you have the wrong shop",
    "does not work here", "not the owner", "not authorised", "not authorized", "galat number",
    "i don't handle orders", "i do not handle orders", "i don't work there",
    "गलत नंबर", "हमारी दुकान नहीं", "தவறான எண்",
)
CALLBACK = (
    "call back", "call me back", "callback", "call me later", "call later", "call me after", "call after",
    "call me at", "call tomorrow", "call me tomorrow", "busy", "baad mein call", "baad me call", "phone karna",
    "बाद में कॉल", "फिर फोन", "बाद में फोन", "व्यस्त", "बाद में", "பிறகு அழை",
)
CALLBACK_REFUSAL = (
    "no callback", "don't want a callback", "do not want a callback", "don't call me back", "do not call me back",
)
COMPLAINT = (
    "wrong quantity", "incorrect quantity", "wrong order", "incorrect order", "last order was wrong",
    "missing items", "short delivered", "damaged", "complaint", "previous order issue",
    "galat maal", "galat quantity", "कम आया", "गलत माल", "गलत क्वांटिटी", "புகார்", "தவறாக வந்தது",
)
HUMAN = (
    "human", "sales rep", "representative", "manager", "real person", "salesperson", "speak to someone",
    "sales wale", "salesperson se", "बात कराओ", "सेल्स वाले", "பிரதிநிதி",
)
BOXES = ("box", "boxes", "carton", "cartons", "case", "cases", "peti", "dabba", "डब्बा", "पेटी", "பெட்டி")
PRICE = (
    "price", "cost", "rate", "mrp", "kitne ka", "kitna hai", "भाव", "दाम", "रेट", "कीमत", "वிலை",
    "how much", "rupees",
)
PACK_OPTIONS = ("pack sizes", "available sizes", "sizes", "which packs", "kaun se pack", "कौन से पैक", "அளவுகள்")
STOCK_QUESTION = ("available", "availability", "in stock", "do you have", "stock available", "मिलेगा", "उपलब्ध", "உள்ளதா")
REORDER = (
    "running low", "low stock", "short on", "what do you suggest", "suggest", "recommend", "what should i order",
    "stock kam", "kam hai", "खत्म", "कम है", "क्या लेना", "kurai", "குறைவு",
)
VAGUE = (
    "a few", "few more", "some more", "couple more", "usual amount", "the usual", "same as last time",
    "thoda aur", "thode aur", "थोड़ा और", "थोड़े और", "kuch aur", "more than last time", "சில",
)
ADD = ("add", "also", "aur", "और", "plus", "add in", "மேலும்")
REMOVE = ("remove", "drop", "cancel", "take off", "delete", "skip", "hata do", "hata dijiye", "हटा", "நீக்கு")
ORDER = (
    "send", "give me", "want", "need", "order", "pieces", "bottles", "packs",
    "de do", "de dijiye", "bhej", "bhejo", "laga do", "chahiye", "भेज", "दीजिए", "चाहिए",
    "கொடுங்கள்", "வேண்டும்", "அனுப்புங்கள்",
)
HOLD_ORDER = (
    "don't send", "do not send", "don't add", "do not add", "don't order", "do not order",
    "don't want", "do not want", "don't include", "do not include", "hold off",
    "mat bhejo", "mat bhejna", "मत भेज", "मत भेजो", "मत भेजिए", "मत भेजना", "भेजना मत",
    "அனுப்ப வேண்டாம்",
)
CORRECTION = ("make that", "make it", "make the", "change", "correct it", "replace", "update", "set it",
              "set the", "reduce to", "increase to")
PAST_DELIVERY = ("last order", "previous order", "arrived", "delivered", "delivery", "pichli baar", "पिछली बार")
MISSING_DELIVERY = ("were missing", "was missing", "missing from", "never arrived", "didn't receive", "did not receive")
ORDER_ACTIONS = (
    "send", "give me", "i want", "i need", "i d like", "order me", "please order", "can i get",
    "de do", "de dijiye", "bhej", "bhejo", "laga do", "chahiye", "भेज", "भेजिए", "दीजिए", "चाहिए",
    "கொடுங்கள்", "குடுங்கள்", "வேண்டும்", "அனுப்புங்கள்",
)
CONDITIONS = ("if", "only when", "only with", "only on", "provided that", "as long as", "subject to",
              "अगर", "यदि", "agar", "என்றால்")
RELEASE_CONDITION = (
    "continue without that condition", "remove that condition", "go ahead without that condition",
    "उस शर्त के बिना आगे बढ़ें", "அந்த நிபந்தனை இல்லாமல் தொடருங்கள்",
)
DELIVERY_QUESTION = (
    "delivery", "deliver", "delivered by", "arrive", "arrival", "where is the order", "order status",
    "did my last order go through", "has my order shipped", "ship", "shipping", "drop off",
    "डिलीवरी", "कब आएगा", "விநியோகம்",
)
ORDER_DEADLINE = ("tomorrow", "today", "next week", "before lunch", "by monday", "by tuesday",
                  "by wednesday", "by thursday", "by friday", "by saturday", "by sunday", "कल तक", "நாளைக்குள்")
TERMS_QUESTION = ("credit", "payment terms", "udhaar", "उधार", "கடன்")
PRODUCT_INFORMATION = (
    "ingredient", "ingredients", "allergy", "allergies", "allergic", "allergen", "expiry", "expires",
    "contains peanuts", "एलर्जी", "ஒவ்வாமை",
)
MARGIN_QUESTION = ("margin", "markup", "profit", "cheaper per", "cheapest per", "मार्जिन", "லாபம்")
STOCK_REPORT = ("i still have", "we still have", "i have", "we have", "on my shelf", "on hand",
                "mere paas", "मेरे पास", "हमारे पास", "என்னிடம்")
PLANNING_QUESTION = ("be enough", "enough for", "how many should", "how much should", "do i need",
                     "will i need", "i want to know", "i need to know")
BUDGET_WORDS = ("budget", "spend", "बजट", "பட்ஜெட்")
STRICT_CAP = ("under", "below", "less than")
CAP_WORDS = STRICT_CAP + ("at most", "no more than", "maximum", "up to", "exceed", "के अंदर", "तक", "க்குள்")
CURRENCY = ("rupees", "rupee", "inr", "rs", "रुपये", "रुपए", "ரூபாய்")
REPEAT_LAST = ("same as last time", "same quantity as last time", "same order as last time", "repeat my last order",
               "usual amount", "the usual", "पिछली बार जितना", "last time jitna")

NUMERALS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
for ten, word in enumerate(("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"), 2):
    NUMERALS[word] = ten * 10
    for digit, unit in enumerate(("one", "two", "three", "four", "five", "six", "seven", "eight", "nine"), 1):
        NUMERALS[f"{word} {unit}"] = ten * 10 + digit
NUMERALS.update({
    "a dozen": 12, "one dozen": 12, "dozen": 12, "ek darjan": 12, "darjan": 12,
    "एक दर्जन": 12, "दर्जन": 12, "एक दरजन": 12, "दरजन": 12, "அரை டஜன்": 6, "ஒரு டஜன்": 12, "டஜன்": 12,
    "half a dozen": 6, "half dozen": 6, "aadha darjan": 6, "आधा दर्जन": 6,
    "ek": 1, "do": 2, "teen": 3, "chaar": 4, "char": 4, "paanch": 5, "panch": 5,
    "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11, "barah": 12,
    "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16, "satrah": 17, "atharah": 18,
    "unnees": 19, "bees": 20, "pachis": 25, "tees": 30, "chalis": 40, "pachas": 50,
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6,
    "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "तेरह": 13,
    "चौदह": 14, "पंद्रह": 15, "पन्द्रह": 15, "सोलह": 16, "सत्रह": 17, "अठारह": 18,
    "उन्नीस": 19, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50,
    "ஒன்று": 1, "ஒரு": 1, "இரண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5, "ஆறு": 6,
    "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10, "பன்னிரண்டு": 12,
    "பதினைந்து": 15, "இருபது": 20, "ஐம்பது": 50,
})
NUMERALS = {normalize(word): value for word, value in NUMERALS.items()}
WORD_NUMBER = "|".join(re.escape(word) for word in sorted(NUMERALS, key=len, reverse=True))
VOLUME_WORD = r"lit(?:er|re)s?|ltr?s?|l|लीटर|लिटर|லிட்டர்"
MILLILITRE_WORD = (
    r"ml|millilit(?:er|re)s?|एमएल|एम एल|मिलीलीटर|मिलिलीटर|मिली लीटर|मिली लिटर|"
    r"மில்லிலிட்டர்|மில்லிலிட்ட|மில்லி லிட்டர்|மிலி"
)
SIZE_RE = re.compile(rf"(?<!\S)(\d+(?:\.\d+)?)\s+({MILLILITRE_WORD}|kg|g|gm|grams?|{VOLUME_WORD}|ग्राम)(?!\S)")
NUMBER_RE = re.compile(rf"(?<!\S)(-?\d+(?:\.\d+)?|{WORD_NUMBER})(?!\S)")
SKU_RE = re.compile(r"(?<!\S)p0\d{2}(?!\S)")
LOCALE_PHRASES = {
    "en-IN": ("speak english", "in english", "switch to english", "english please", "english mein", "अंग्रेज़ी में", "अंग्रेजी में"),
    "hi-IN": ("speak hindi", "in hindi", "hindi please", "hindi mein", "हिंदी में", "हिन्दी में"),
    "ta-IN": ("speak tamil", "in tamil", "tamil please", "தமிழில்", "தமிழ்ல"),
}
NATIVE_BRANDS = {
    "पैराशूट": "parachute", "पैराशुट": "parachute", "पॅराशूट": "parachute", "पेराशूट": "parachute",
    "प्या शूट": "parachute", "पेरा शूट": "parachute", "பாராசூட்": "parachute",
    "பாராசுட்": "parachute", "பார் ஆசுட்": "parachute",
    "पैराशूट नारियल तेल": "parachute coconut oil", "parashoot": "parachute", "parashute": "parachute",
    "सफोला गोल्ड": "saffola gold", "सफ़ोला गोल्ड": "saffola gold", "சஃபோலா கோல்ட்": "saffola gold",
    "सफोला": "saffola", "सफ़ोला": "saffola", "சஃபோலா": "saffola", "safola": "saffola",
    "लिवॉन": "livon", "लिवोन": "livon", "லிவான்": "livon", "लिवॉन सीरम": "livon serum",
    "सेट वेट": "set wet", "सेटवेट": "set wet", "செட் வெட்": "set wet",
    "निहार": "nihar", "நிஹார்": "nihar", "ओट्स": "oats", "ஓட்ஸ்": "oats",
    "एलो वेरा": "aloe vera", "जैस्मिन": "jasmine", "narial tel": "coconut oil",
    "पाँच सौ": "500", "पांच सौ": "500", "पान्सो": "500", "पांसो": "500", "पाँच्शो": "500",
    "पचास": "50", "दो सौ": "200", "सौ": "100",
    "five hundred": "500", "two hundred": "200", "one hundred": "100",
    "ஐநூறு": "500", "இருநூறு": "200", "நூறு": "100",
}
BRAND_FORMS = {
    "parachute": "Parachute", "saffola": "Saffola", "livon": "Livon",
    "set wet": "Set Wet", "nihar": "Nihar",
}
VARIANTS = (
    ("peanut butter", ("peanut butter",)), ("masala oats", ("masala oats",)),
    ("jasmine", ("jasmine",)), ("aloe vera", ("aloe vera", "aloe")),
    ("hair cream", ("hair cream",)), ("hair gel", ("hair gel", "gel")),
    ("deodorant", ("deodorant", "deo")), ("honey", ("honey",)),
    ("gold", ("gold",)), ("active", ("active",)),
    ("saffola oats", ("saffola oats", "plain oats", "regular oats")),
    ("oats", ("oats",)), ("serum", ("serum",)),
    ("coconut oil", ("coconut oil", "coconut", "नारियल तेल", "தேங்காய் எண்ணெய்")),
)


@dataclass(frozen=True)
class Edit:
    product: str = ""
    quantity: int | None = None
    unit: str = "pack"
    operation: str = "set"


@dataclass(frozen=True)
class Turn:
    intent: str
    locale: str | None = None
    edits: tuple = ()
    explicit_language: bool = False
    source: str = "rules"
    budget_paise: int | None = None


def alias_text(text):
    padded = f" {normalize(text)} "
    for alias, canonical in sorted(NATIVE_BRANDS.items(), key=lambda item: -len(item[0])):
        padded = padded.replace(f" {alias} ", f" {canonical} ")
    return padded.strip()


def canonical_size(match):
    number, unit = match.groups()
    if re.fullmatch(MILLILITRE_WORD, unit):
        return f"{number} ml"
    if unit in {"g", "gm", "gram", "grams", "ग्राम"}:
        return f"{number} g"
    return f"{number} {'kg' if unit == 'kg' else 'litre'}"


def match_products(catalogue, utterance, restrict=()):
    """Match canonical identifiers/aliases, with pack filtering and no fuzzy substitution."""
    text = alias_text(utterance)
    items = [catalogue.products[sku] for sku in restrict] if restrict else list(catalogue.products.values())
    explicit_skus = {m.group().upper() for m in SKU_RE.finditer(text)}
    if explicit_skus:
        return [product for product in items if product.sku in explicit_skus], True
    brands = [brand for form, brand in BRAND_FORMS.items() if contains(text, form)]
    variant = next((word for word, terms in VARIANTS if any_phrase(text, terms)), None)
    all_sizes = [canonical_size(match) for match in SIZE_RE.finditer(text)]
    pack_sizes = {product.pack for product in catalogue.products.values()}
    sizes = set(size for size in all_sizes if size in pack_sizes)
    reference = bool(brands or variant or sizes)
    if brands:
        items = [product for product in items if product.brand in brands]
    if variant:
        items = [product for product in items if variant in product.name.lower()]
    if sizes:
        items = [product for product in items if product.pack in sizes]
    elif all_sizes and not any(size.endswith(" litre") for size in all_sizes):
        return [], True
    if brands == ["Parachute"] and sizes and variant is None and len(items) > 1:
        flagship = [product for product in items if product.name == "Parachute Coconut Oil"]
        if flagship:
            items = flagship
    if not reference:
        return [], False
    if not restrict and not (brands or variant):
        return [], True
    return items, True


def parse_number(raw):
    raw = normalize(raw)
    if raw in NUMERALS:
        return NUMERALS[raw]
    if re.fullmatch(r"-?\d{1,7}", raw):
        return int(raw)
    return None


def quantities(utterance, known_sizes):
    """Detect quantities separately from a product's descriptive pack size."""
    text = alias_text(utterance)
    text = re.sub(r"(?<!\S)(?:that|this) one(?!\S)", "it", text)
    if any_phrase(text, BOXES):
        return None, "box"
    if any_phrase(text, VAGUE):
        return None, "unclear"
    if any_phrase(text, ("and a half", "point five", "साढ़े", "डेढ़", "புள்ளி")):
        return None, "unclear"
    change = re.search(rf"(?<!\S)from ({WORD_NUMBER}|\d+) to ({WORD_NUMBER}|\d+)(?!\S)", text)
    if change and any_phrase(text, ("change", "correct", "replace", "make", "update")):
        text = text[:change.start()] + change[2] + text[change.end():]
    if re.search(r"(?<!\S)\d+(?:\.\d+)?\s*(?:to|or|ya|या|முதல்|-)\s*\d+(?!\S)", text):
        return None, "unclear"
    if re.search(r"(?<!\S)[-−–—]\s*\d", utterance) or any_phrase(text, ("minus", "negative")):
        return None, "unclear"
    volume = []
    for match in SIZE_RE.finditer(text):
        size = canonical_size(match)
        if size.endswith(" litre") and size not in known_sizes:
            value = parse_number(match.group(1))
            if value is None:
                return None, "unclear"
            volume.append(value)
    if volume:
        return (volume[0], "litre") if len(volume) == 1 else (None, "unclear")
    spoken_volume = re.search(rf"(?<!\S)({WORD_NUMBER})\s+(?:{VOLUME_WORD})(?!\S)", text)
    if spoken_volume:
        return parse_number(spoken_volume.group(1)), "litre"
    text = SIZE_RE.sub(" ", SKU_RE.sub(" ", text))
    text = re.sub(r"(?<!\S)do (?=i |you |we |they )", "", text)
    text = re.sub(r"(?<!\S)(?:de do|kar do|laga do|bhej do)(?!\S)", " ", text)
    matches = [parse_number(match.group()) for match in NUMBER_RE.finditer(text)]
    if len(matches) == 1 and matches[0] is not None:
        return matches[0], "pack"
    return None, "unclear" if matches else "pack"


CONTEXT_WORDS = set("""
    actually also and please can could you would i want need make set change replace send give me reduce update
    it that this ones same quantity qty instead now order pack packs piece pieces bottle bottles unit
    units pouches sachets from to more extra add increase decrease only the yes no ji haan han aur ke ka
    laga kar bhej bhejo de dijiye chahiye bhejna do please karo हाँ जी नहीं भेज भेजिए दे दीजिए का के
    चाहिए रखिए लगा लगाइए कर और पीस पैक इतने बस டஜன் பேக் பாக்கெட் கொடுங்கள் வேண்டும் அனுப்புங்கள் சரி
""".split())


def contextual_quantity(utterance):
    """A bare amount or deictic phrase can refer to the last product."""
    text = normalize(utterance)
    for phrases in LOCALE_PHRASES.values():
        for phrase in phrases:
            text = text.replace(normalize(phrase), " ")
    text = re.sub(r"^(?:that s|that is|this is) (?:the )?wrong quantity ", "", text)
    text = NUMBER_RE.sub(" ", text)
    return bool(text.strip() or normalize(utterance)) and set(text.split()) <= CONTEXT_WORDS


def explicit_locale(text):
    return next((locale for locale, phrases in LOCALE_PHRASES.items() if any_phrase(text, phrases)), None)


def switch_only(text):
    return any(
        text == normalize(phrase)
        for phrases in LOCALE_PHRASES.values()
        for phrase in phrases
    )


def detected_locale(text, current, speech_locale=None):
    explicit = explicit_locale(text)
    if explicit:
        return explicit
    if any("\u0b80" <= letter <= "\u0bff" for letter in text):
        return "ta-IN"
    if any("\u0900" <= letter <= "\u097f" for letter in text) or any_phrase(
        text, ("haan", "ji", "nahi", "de dijiye", "chahiye", "kam hai", "pandrah", "ek darjan", "aur", "bhej do"),
    ):
        return "hi-IN"
    if len(text.split()) >= 3:
        if speech_locale in LOCALES:
            return speech_locale
        if any_phrase(text, ("actually", "could you", "can you", "can i", "i m", "i am", "make that",
                             "please", "i need", "i want", "instead", "what is", "tomorrow")):
            return "en-IN"
    return current


def budget_amount(utterance):
    """Accept a single positive amount in the stated cap; ask when the amount is ambiguous."""
    text = normalize(utterance)
    if any_phrase(text, ("thousand", "hundred", "lakh", "crore", "हज़ार", "ஆயிரம்")):
        return None
    tokens = re.findall(r"(?<![\w,.])[-−+]?\d[\d,]*(?:\.\d+)?(?![\w,]|\.(?=\d))", utterance)
    if len(tokens) != 1 or not re.fullmatch(
        r"(?:\d{1,7}|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?", tokens[0],
    ):
        return None
    value = Decimal(tokens[0].replace(",", ""))
    if not 0 < value <= 9_999_999:
        return None
    return int(value * 100) - any_phrase(text, STRICT_CAP)


def rule_turn(utterance, state, catalogue, *, speech_locale=None):
    text = normalize(utterance)
    current = state["locale"]
    locale = detected_locale(text, current, speech_locale)
    explicit = explicit_locale(text) is not None
    turn = lambda intent, edits=(): Turn(intent, locale, edits, explicit)

    if not text or text in {"unclear", "inaudible", "garbled"}:
        return turn("unclear")
    temporary = any_phrase(text, ("don't call now", "do not call now", "don't call until", "do not call until",
                                  "don't call at", "do not call at", "मत करना अभी"))
    refuses_callback = any_phrase(text, CALLBACK_REFUSAL)
    if any_phrase(text, OPTOUT) and not (temporary or refuses_callback):
        return turn("opt_out")
    if any_phrase(text, WRONG) or (state["phase"] == "verify" and any_phrase(text, ("this is not",))):
        return turn("wrong_contact")
    correcting_draft = bool(state["basket"]) and any_phrase(text, CORRECTION) and not any_phrase(text, PAST_DELIVERY)
    if ((any_phrase(text, COMPLAINT) and not correcting_draft)
            or (any_phrase(text, PAST_DELIVERY) and any_phrase(text, MISSING_DELIVERY))):
        return turn("complaint")
    if any_phrase(text, HUMAN):
        return turn("human")
    if refuses_callback:
        return turn("decline")
    if any_phrase(text, CALLBACK) or temporary:
        return turn("callback")
    if any_phrase(text, ("competitor", "promotion from", "competitor promotion", "प्रतियोगी")):
        return turn("insight")
    if text in {"no", "nope", "nahi", "nahin", "नहीं", "இல்லை"} or any_phrase(text, DECLINE):
        return turn("decline")
    if any_phrase(text, HOLD_ORDER) and not any_phrase(text, ("don't want to spend", "do not want to spend")):
        return turn("hold_order")
    if text in AFFIRM and any(mark in utterance for mark in ("?", "？", "؟")):
        return turn("summary" if state["phase"] == "shop" and state["basket"] else "unclear")
    if text in AFFIRM or (state["phase"] in {"verify", "permission", "shop"} and text in ACKNOWLEDGEMENT):
        return turn("affirm")
    if text == "हाजी" and (state["phase"] in {"verify", "permission"} or state.get("offer")):
        return turn("affirm")
    if state["phase"] == "permission" and text in PERMISSION_ONLY:
        return turn("affirm")
    if state["phase"] == "verify":
        introduced_store = (
            state.get("contact_store") and contains(text, state["contact_store"])
            and any_phrase(text, ("this is", "speaking for", "i handle orders for", "haan", "हाँ", "ஆம்"))
        )
        if text in IDENTITY_ONLY or introduced_store:
            return turn("identity")
    if explicit and switch_only(text):
        return turn("language")
    if any_phrase(text, ("cancel the order", "cancel my order", "cancel everything", "clear basket",
                         "cancel it all", "don't place the order", "do not place the order", "ऑर्डर कैंसल")):
        return turn("cancel")
    if text in {normalize(phrase) for phrase in RELEASE_CONDITION}:
        return turn("release_condition")
    wants_order = any_phrase(text, ORDER_ACTIONS + CORRECTION + REMOVE + ADD)
    if any_phrase(text, ("only if", "provided that")) or (
        (wants_order or state["summary"] or text.startswith(("if ", "yes if "))) and any_phrase(text, CONDITIONS)
    ) or (wants_order and any_phrase(text, ORDER_DEADLINE)):
        return turn("conditional_order")
    has_currency = "₹" in utterance or any_phrase(text, CURRENCY)
    budget_answer = state.get("budget_pending") and not wants_order and (
        has_currency or re.fullmatch(r"[\d,. ]+", utterance)
    )
    total_cap = any_phrase(text, CAP_WORDS) and (has_currency or any_phrase(text, ("total", "bill", "basket value")))
    if any_phrase(text, BUDGET_WORDS) or total_cap or budget_answer:
        return Turn("budget", locale, explicit_language=explicit, budget_paise=budget_amount(utterance))
    if any_phrase(text, ("discount", "scheme", "छूट", "தள்ளுபடி")):
        return turn("discount")
    if any_phrase(text, PRODUCT_INFORMATION):
        return turn("product_information")
    if any_phrase(text, DELIVERY_QUESTION + TERMS_QUESTION):
        if wants_order:
            return turn("conditional_order")
        return turn("service_question")
    if any_phrase(text, MARGIN_QUESTION):
        return turn("margin_question")
    if any_phrase(text, ("whatsapp", "text me", "send a message", "price list on")):
        return turn("message_question")
    if any_phrase(text, REPEAT_LAST) and not any_phrase(text, ("more than last time", "less than last time", "a few")):
        _, reference = match_products(catalogue, utterance)
        return turn("repeat_line", (Edit(utterance),) if reference else ())
    if any_phrase(text, PLANNING_QUESTION) or (any_phrase(text, STOCK_REPORT) and not any_phrase(text, REORDER)):
        return turn("shelf_stock")
    if any_phrase(text, ("read it back", "read back", "summarize", "summarise", "confirm my order", "what is my order",
                         "that's all", "that is all", "nothing else", "bas itna", "बस इतना", "confirm order")):
        return turn("summary")
    if any_phrase(text, ("larger pack", "larger size", "bigger pack", "bigger size", "bada pack", "बड़ा पैक", "பெரிய பேக்")):
        _, reference = match_products(catalogue, utterance)
        return turn("larger_pack", (Edit(utterance),) if reference else ())

    parts = [part.strip() for part in re.split(r"\s+(?:and|aur|और|மேலும்)\s+|;+", utterance, flags=re.I) if part.strip()]
    if len(parts) > 8:
        return turn("unclear")
    if len(parts) <= 1 or not all(match_products(catalogue, part)[1] for part in parts):
        parts = [utterance]
    edits = []
    for part in parts:
        segment = alias_text(part)
        detected, reference = match_products(catalogue, part)
        scope = detected or list(catalogue.products.values())
        quantity, unit = quantities(part, {p.pack for p in scope})
        operation = "remove" if any_phrase(segment, REMOVE) and reference else "set"
        if any_phrase(segment, ("more", "extra", "aur badha", "और बढ़ा")) and unit == "pack":
            operation = "add"
        if (reference or quantity is not None or unit != "pack") and (
            reference or state["focus"] or state["pending"] or any_phrase(segment, ORDER)
        ):
            if not reference and unit == "pack" and quantity is not None and not contextual_quantity(part):
                return turn("unclear")
            edits.append(Edit(part if reference else "", quantity, unit, operation))

    if any_phrase(text, PRICE):
        return turn("quote", tuple(edits))
    if any_phrase(text, PACK_OPTIONS + STOCK_QUESTION):
        return turn("discover", tuple(edits))
    if any_phrase(text, REORDER) and not any(edit.quantity is not None or edit.operation == "remove" for edit in edits):
        if edits or any_phrase(text, ("suggest", "recommend", "what should i order", "क्या लेना")):
            return turn("recommend", tuple(edits))
        return turn("needs")
    pending_kind = (state["pending"] or {}).get("kind")
    awaiting_quantity = pending_kind in {"quantity", "stock", "product"}
    bare_quantity = bool(state["focus"] or awaiting_quantity) and contextual_quantity(utterance)
    if edits and (wants_order or bare_quantity or (awaiting_quantity and any(edit.product for edit in edits))):
        return turn("edit", tuple(edits))
    if edits:
        return turn("discover", tuple(edits))
    if explicit:
        return turn("language")
    return turn("unknown")
