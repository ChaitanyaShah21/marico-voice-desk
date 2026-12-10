"""Interpret language without giving a model authority over stock or orders."""

from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import re
import unicodedata


LOCALES = ("en-IN", "hi-IN", "ta-IN")


@lru_cache(maxsize=8192)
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
    "confirm", "yes confirm", "confirm it",
    "confirmed", "please confirm", "please confirm the order", "confirm the order",
    "place the order", "yes place the order", "yes please place it", "place it",
    "yes go ahead and place the order",
    "haan", "han", "ha", "haan ji", "han ji", "ji haan", "ha ji",
    "haan confirm kar dijiye", "haan confirm kijiye", "haan confirm kar do",
    "haan order laga dijiye", "haan order place kar dijiye", "order kar dijiye",
    "confirm kar dijiye", "confirm kar do", "ji confirm kar dijiye", "bilkul confirm kijiye",
    "हाँ", "हां", "हाँ जी", "हां जी", "जी हाँ", "जी हां",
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
    "சரி", "sari",
}
# A natural "yes, go ahead and place it" uses a small vocabulary. Every word must come from it, so a
# negation, condition, product or quantity keeps the turn out of the confirmation path.
AFFIRM_VERBS = re.compile(
    r"(?<!\S)(?:laga do|laga dijiye|kar do|kar dijiye|de do|de dijiye|लगा दो|लगा दीजिए|लगा दीजिये|"
    r"कर दो|कर दीजिए|कर दीजिये|दे दो|दे दीजिए|दे दीजिये)(?!\S)"
)
AFFIRM_WORDS = set(normalize("""
    yes yeah yep sure please confirm place the order it go ahead now okay ok done fine alright
    haan han ha ji bilkul theek thik hai sahi laga lagao lagaiye order karo
    हाँ हां हा जी बिल्कुल बिलकुल ठीक है सही कन्फर्म confirm ऑर्डर लगाइए लगाओ अभी करो VERB
    ஆம் ஆமாம் சரி
""").split()) | {"verb"}
STRONG_AFFIRM = set(normalize("""
    yes yeah yep sure confirm place ahead haan han ha bilkul laga lagao lagaiye
    हाँ हां हा बिल्कुल बिलकुल कन्फर्म लगाइए लगाओ ஆம் ஆமாம் verb
""").split())
SOFT_ONLY = set(normalize("ok okay fine alright theek thik hai ठीक है sahi सही done").split())


def affirmation_words(text):
    words = AFFIRM_VERBS.sub(" verb ", text).split()
    return words if words and set(words) <= AFFIRM_WORDS else None


def is_affirmation(text):
    """A short reply made only of agreement words, such as 'हाँ order लगा दो' or 'ok, go ahead'."""
    words = affirmation_words(text)
    return bool(words) and bool(set(words) & (STRONG_AFFIRM | SOFT_ONLY))


CONFIRM_ORDER = (
    "order laga do", "order laga dijiye", "order lagao", "order lagaiye", "order lagane", "order laga",
    "order place", "place the order", "place my order", "place it", "confirm the order", "confirm my order",
    "confirm kar do", "confirm kar dijiye", "order confirm", "order kar do", "order kar dijiye", "book kar do",
    "pakka kar do", "go ahead and place", "ऑर्डर लगा", "order लगा", "ऑर्डर लगाने", "order लगाने", "ऑर्डर कर दीजिए",
    "ऑर्डर कर दो", "order कर दो", "order कर दीजिए", "कन्फर्म कर", "confirm कर", "पक्का कर दो", "पक्का कर दीजिए",
    "बुक कर दो", "लगा दीजिए", "लगा दो", "laga dijiye",
)
CONFIRM_BLOCK = (
    "mat", "मत", "don't", "do not", "not yet", "abhi nahi", "अभी नहीं", "ruko", "रुको", "रुकिए", "wait", "hold",
    "cancel", "कैंसल", "baad mein", "बाद में", "nahi lagana", "नहीं लगाना", "if", "agar", "अगर", "before", "पहले",
)
SAID = ("bola", "बोला", "kaha", "कहा", "said", "told")


# Words that set a spoken number aside: "2 से कुछ नहीं होगा", "50 ज्यादा बोल दिया", "not 20".
SET_ASIDE = ("नहीं", "nahi", "nahin", "ज़्यादा", "ज्यादा", "zyada", "jyada", "कम", "kam", "galat", "गलत", "wrong",
             "too", "से", "se", "not", "no", "instead", "बोल दिया", "bol diya", "mistake", "गलती", "galti")


def explicit_confirmation(text, question=False):
    """"मैंने कहा जी order लगा दीजिए" is an instruction to place the order, even with extra words around it."""
    if not any_phrase(text, CONFIRM_ORDER) or any_phrase(text, CONFIRM_BLOCK) or re.search(r"\d", text):
        return False
    return not question or any_phrase(text, SAID)


def is_order_confirmation(text):
    """Placing an order needs a clear yes or an explicit instruction, not a soft 'ok' or 'correct'."""
    if text in ORDER_CONFIRMATIONS or text in {"ji", "jee", "जी", "ji ji", "जी जी"} or explicit_confirmation(text):
        return True
    words = affirmation_words(text)
    return bool(words) and bool(set(words) & STRONG_AFFIRM)
IDENTITY_ONLY = {
    "speaking", "yes speaking", "yes i handle orders", "i handle orders", "yes i do",
    "ji bol raha hoon", "haan bol raha hoon", "हाँ मैं ऑर्डर संभालता हूँ", "हां मैं ऑर्डर संभालता हूं",
    "हाँ मैं ही देखता हूँ", "हां मैं ही देखता हूं", "हाँ मैं ही देखती हूँ", "हां मैं ही देखती हूं",
    "ஆமாம் ஆர்டர் செய்வது நான்தான்", "ஆமாம் ஆர்டா செய்வது நான்தான்", "ஆமாம் ஆர்டா செய்வது நந்தான்",
}
IDENTITY_STATEMENTS = (
    "i handle orders", "i handle the orders", "i manage orders", "i look after orders", "i look after the orders", "i take care of orders",
    "order sambhalta", "order sambhalti", "orders sambhalta", "orders sambhalti",
    "order handle karta", "order handle karti", "ऑर्डर मैं देखता", "ऑर्डर मैं देखती",
    "order संभालता", "order संभालती", "ऑर्डर संभालता", "ऑर्डर संभालती",
    "ஆர்டர் செய்வது நான்தான்",
)
ORDER_HANDLER = re.compile(r"\b(?:orders?|ऑर्डर|ऑर्डर्स) (?:देखता|देखती|dekhta|dekhti)(?= |$)")
SELF_HANDLER = re.compile(
    r"(?:(?:हाँ|हां|हा|जी|haan|han|ha|ji) )*(?:मैं|main|mai) (?:ही |hi )?"
    r"(?:देखता|देखती|संभालता|संभालती|dekhta|dekhti|sambhalta|sambhalti|karta|karti|करता|करती)(?: (?:हूँ|हूं|hoon|hun|hu))?"
)
OPENING_HESITATION = ("no", "not", "don't", "नहीं", "नही", "nahi", "nahin", "मत", "mat", "maybe", "शायद", "shayad", "இல்லை")
HINDI_INVITATION = re.compile(r"(?:(?:हाँ|हां|हा|जी|haan|han|ha|ji|आप|aap) )*(?:बोलिए|बोलिये|बोलो|बताइए|बताइये|कहिए|कहिये|खाइए|boliye|bolie|bolo|bataiye|kahiye|kahie)(?: (?:कहिए|कहिये|बोलिए|बोलिये|kahiye|boliye))*")
PERMISSION_ONLY = {
    "go ahead", "please go ahead", "yes go ahead", "go ahead please", "go on", "please go on", "say it", "please say it",
    "tell me", "please tell me", "yes tell me", "speak", "yes say it", "yes now is fine", "now is fine", "हाँ अभी बात कर सकते हैं",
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
    "kal baat", "कल बात", "baad mein baat", "baad me baat", "talk later", "talk tomorrow", "speak tomorrow",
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
    "price", "cost", "rate", "mrp", "kitne ka", "kitna hai", "भाव", "दाम", "रेट", "कीमत", "விலை",
    "how much", "rupees", "bhaav", "bhav", "daam", "kimat", "keemat",
)
PACK_OPTIONS = ("pack sizes", "available sizes", "sizes", "which packs", "which pack sizes", "what packs", "kaun se pack",
                "konse pack", "कौन से पैक", "कौन कौन से पैक", "कौन से pack", "कौन कौन से pack", "कौन से साइज़",
                "कितने पैक में", "kaun kaun se pack", "அளவுகள்")
STOCK_QUESTION = ("available", "availability", "in stock", "do you have", "stock available", "मिलेगा", "उपलब्ध", "உள்ளதா",
                  "how much stock", "how many in stock", "stock kitna", "kitna stock", "stock कितना", "कितना स्टॉक",
                  "स्टॉक कितना", "stock कितने", "कितने हैं", "है क्या", "hai kya", "milega", "मिल जाएगा", "இருப்பு உள்ளதா")
STOCK_WORDS = ("stock", "स्टॉक", "available", "उपलब्ध", "இருப்பு")
STRONG_PRICE = ("price", "cost", "rate", "mrp", "भाव", "दाम", "रेट", "कीमत", "விலை", "bhaav", "bhav", "daam",
                "kimat", "keemat")
CATALOGUE_BROWSE = ("what else", "what products", "which products", "what items", "which items", "what other",
                    "which other", "other oils", "which oils", "what oils", "what all", "what do you have",
                    "what have you got", "what can i order", "product list", "क्या क्या", "और कौन से", "और कौन सा",
                    "कौन कौन से", "कौन से तेल", "कौन सा तेल", "kaun kaun se", "kya kya", "इसके अलावा", "दूसरे",
                    "क्या मिलता", "kaun se products", "konse products", "kaunse products", "which brands", "what brands", "कौन सी कंपनी", "कौन से brand", "வேறு")
PACK_WORDS = ("pack", "packs", "size", "sizes", "पैक", "साइज़", "साइज", "பேக்", "அளவு")
OIL_WORDS = ("oil", "oils", "tel", "तेल", "எண்ணெய்")
# Most specific range first. Each predicate selects catalogue products for a spoken range.
CATEGORIES = (
    ("coconut_oil", ("coconut oil", "hair oil", "nariyal", "नारियल", "बालों का तेल", "baalon ka tel", "தேங்காய் எண்ணெய்"),
     lambda product: product.category.casefold() == "coconut oil"),
    ("edible_oil", ("edible oil", "cooking oil", "khane ka tel", "खाने का तेल", "refined", "रिफाइंड", "சமையல் எண்ணெய்"),
     lambda product: product.category.casefold() == "edible oil"),
    ("hair_care", ("hair care", "haircare", "hair products", "बालों", "baalon", "balo", "हेयर केयर"),
     lambda product: product.category.casefold() == "coconut oil" or "hair" in product.name.casefold()
     or "serum" in product.name.casefold()),
    ("personal_care", ("personal care", "पर्सनल केयर", "grooming", "cosmetic", "cosmetics", "beauty"),
     lambda product: product.category.casefold() == "personal care"),
    ("foods", ("food", "foods", "khane ka saman", "khane ki cheez", "खाने का सामान", "खाने की चीज़", "breakfast",
               "nashta", "नाश्ता", "खाद्य", "உணவு"),
     lambda product: product.category.casefold() == "foods"),
    ("oil", OIL_WORDS, lambda product: product.category.casefold().endswith("oil")),
)
BROWSE_CUES = ("kya kya", "kya hai", "kya milega", "kaun se", "kaun kaun", "konse", "kaunse", "which", "what",
               "क्या", "कौन", "मिलेगा", "milta", "available", "उपलब्ध", "do you have", "have you got", "என்ன")
DEMAND = ("demand", "zyada bik", "jyada bik", "ज़्यादा बिक", "ज्यादा बिक", "selling well", "sells well", "selling fast",
          "fast moving", "fast selling", "popular", "trending", "chal raha", "chalta hai", "चल रहा", "चलता है",
          "best seller", "bestseller", "best selling", "most sold", "sells the most", "what sells", "sabse zyada bik",
          "सबसे ज़्यादा बिक", "सबसे ज्यादा बिक", "अच्छा चलता", "अच्छा बिक", "achha bik", "hot item")
# A count is not an answer when the retailer negates it ("25 mat bhejo") or is not ordering it.
NEGATED_COUNT = ("mat", "मत", "don't", "do not", "not", "nahi chahiye", "नहीं चाहिए", "nahin chahiye", "no need")
TAKE_OFFER = ("take the offer", "i ll take it", "i will take it", "i ll take that", "add that too", "add it",
              "le lo", "le lenge", "le lunga", "ले लो", "ले लेंगे", "ले लूँगा", "ले लीजिए", "डाल दो", "daal do")
OFFER_QUESTION = ("offer", "offers", "ऑफर", "deal", "deals", "promotion", "promotions", "cashback")


def category_of(text):
    """The most specific spoken product range in a normalized utterance, or None."""
    return next(((key, keep) for key, phrases, keep in CATEGORIES if any_phrase(text, phrases)), (None, None))
OTHER_COMPANIES = ("other companies", "other manufacturers", "non marico", "दूसरी कंपनियों", "दूसरी कंपनी",
                   "दूसरे कंपनियों", "दूसरे companies", "दूसरी companies", "பிற நிறுவனங்கள்")
BASKET_QUESTION = ("in my basket", "in my draft", "already in the order", "did you add", "have you added",
                   "is already added", "add किया है", "एड किया है", "जोड़ा है", "डाला है", "रखा है", "சேர்த்தீர்களா",
                   "what s in my order", "what is in my order", "what have i ordered", "what did i order",
                   "my order so far", "मेरा order क्या", "मेरा ऑर्डर क्या", "मेरे order में क्या", "मेरे ऑर्डर में क्या",
                   "order में क्या", "ऑर्डर में क्या", "क्या क्या लिखा", "क्या लिखा है", "क्या क्या लिया")
TOTAL_QUESTION = ("total", "टोटल", "कुल", "bill kitna", "बिल कितना", "kitna hua", "कितना हुआ", "कितने का हुआ",
                  "कितने का बना", "कितना बना", "how much is my order", "how much does it come", "how much will it be",
                  "order value", "sab milake", "sab mila ke", "सब मिलाके", "सब मिला के", "kitne ka ban", "kitne ka bana",
                  "total kitna", "மொத்தம்")
WHO_QUESTION = ("who is this", "who are you", "who am i speaking", "who is speaking", "who s calling", "who is calling",
                "where are you calling from", "आप कौन", "कौन बोल रहा", "कौन बोल रहे", "kaun bol", "aap kaun",
                "कहाँ से बोल", "kahan se bol", "நீங்கள் யார்", "யார் பேசுவது")
PRODUCT_ABOUT = ("what is", "what s", "tell me about", "what kind of", "क्या है", "क्या होता है", "क्या होती है",
                 "के बारे में", "ke baare mein", "ke bare me", "baare mein", "kya hai", "kya hota", "kya hoti",
                 "samjhao", "समझाओ", "समझाइए", "kaisa", "kaisi", "कैसा", "कैसी", "என்ன பொருள்")
BESTSELLER = ("best seller", "bestseller", "best selling", "most popular", "sells the most", "what sells",
              "सबसे ज़्यादा क्या बिकता", "सबसे ज्यादा क्या बिकता", "सबसे ज़्यादा बिकने", "सबसे ज्यादा बिकने",
              "क्या चलता है", "अच्छा चलता", "zyada bikta", "sabse zyada")
OFFER_REFUSAL = ("रहने दो", "रहने दीजिए", "छोड़ दीजिए", "skip the trial", "leave it", "no thanks")
REORDER = (
    "running low", "low stock", "short on", "what do you suggest", "suggest", "recommend", "what should i order",
    "stock kam", "kam hai", "खत्म", "कम है", "क्या लेना", "kurai", "குறைவு",
)
RECOMMEND = ("suggest", "recommend", "what should i order", "क्या लेना")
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
    "i ll take", "i will take", "put me down for", "can i have",
    "de do", "de dijiye", "bhej", "bhejo", "laga do", "chahiye", "भेज", "भेजिए", "दीजिए", "चाहिए",
    "कर दो", "कर दीजिए", "restock", "replenish", "डाल दो", "डाल दीजिए", "daal do", "dal do", "लिख दो", "लिख लो",
    "likh do", "likh lo", "रख दो", "रख लो", "rakh do", "जोड़ दो", "जोड़ दीजिए", "jod do", "मंगवाना", "मँगवाना",
    "put down", "add", "order करने", "ऑर्डर करने", "order karne", "order karna", "ऑर्डर करना", "order करना",
    "मँगवाने", "मंगवाने", "mangwane", "mangwana",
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
    r"ml|millilit(?:er|re)s?|millimet(?:er|re)s?|एमएल|एम एल|मिलीलीटर|मिलिलीटर|मिली लीटर|मिली लिटर|"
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
    "sabola": "saffola", "saffolla": "saffola", "safolla": "saffola", "shafola": "saffola", "saphola": "saffola",
    "सबोला": "saffola", "सफोल": "saffola", "parashut": "parachute", "parachut": "parachute", "paracute": "parachute",
    "पैराशूट ऑयल": "parachute oil", "livan": "livon", "liwon": "livon", "lewon": "livon", "nihaar": "nihar",
    "nehar": "nihar", "निहार नेचुरल्स": "nihar",
    "लिवॉन": "livon", "लिवोन": "livon", "லிவான்": "livon", "लिवॉन सीरम": "livon serum",
    "सेट वेट": "set wet", "सेटवेट": "set wet", "செட் வெட்": "set wet", "set weight": "set wet", "setwet": "set wet",
    "set vet": "set wet", "सेट वेट डियो": "set wet deodorant", "सेट वेट जेल": "set wet hair gel", "सेट वेट": "set wet",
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
ADVANSED_TERMS = ("advansed", "advanced", "advance", "एडवांस", "एडवांस्ड", "अडवांस")
VARIANTS = (
    ("peanut butter", ("peanut butter",)), ("masala oats", ("masala oats",)),
    ("jasmine", ("jasmine",)), ("aloe vera", ("aloe vera", "aloe")),
    ("advansed", ADVANSED_TERMS),
    ("hair cream", ("hair cream",)), ("hair gel", ("hair gel", "gel")),
    ("deodorant", ("deodorant", "deo")), ("honey", ("honey",)),
    ("gold", ("gold",)), ("active", ("active",)),
    ("saffola oats", ("saffola oats", "plain oats", "regular oats")),
    ("oats", ("oats",)), ("serum", ("serum",)),
    ("coconut oil", ("coconut oil", "coconut", "नारियल तेल", "தேங்காய் எண்ணெய்")),
)
REGULAR_PARACHUTE = ("normal", "regular", "plain", "सादा", "नॉर्मल", "रेगुलर")
EACH_UNIT = r"pieces?|bottles?|packs?|packets?|units?|पीस|पीसेज़|बोतल|बोतलें|पैक|பேக்"
REPEATED_EACH = re.compile(rf"(?<!\S)(\d{{1,7}})-\1 (?:{EACH_UNIT})(?!\S)")
QUANTITY_EACH = re.compile(rf"(?<!\S)({WORD_NUMBER}|\d{{1,7}})(?: (?:{EACH_UNIT}))? each(?!\S)")


# "दो" / "do" is both "two" and the imperative "give/do" in compounds such as "डाल दो".
VERB_DO = re.compile(
    r"(?<!\S)(?:de|kar|laga|bhej|daal|dal|likh|rakh|jod|chhod|rehne|रहने|कर|दे|लगा|भेज|छोड़|डाल|लिख|रख|जोड़|बता)"
    r" (?:do|दो)(?!\S)"
)


@dataclass(frozen=True)
class Edit:
    product: str = ""
    quantity: int | None = None
    unit: str = "pack"
    operation: str = "set"
    alternatives: tuple = ()


@dataclass(frozen=True)
class Turn:
    intent: str
    locale: str | None = None
    edits: tuple = ()
    explicit_language: bool = False
    source: str = "rules"
    budget_paise: int | None = None
    followup: str = ""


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
    if variant is None and brands == ["Parachute"] and any_phrase(text, REGULAR_PARACHUTE):
        variant = "coconut oil"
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
        return None, "box", ()
    if any_phrase(text, VAGUE):
        return None, "unclear", ()
    if any_phrase(text, ("and a half", "point five", "साढ़े", "डेढ़", "புள்ளி")):
        return None, "unclear", ()
    change = re.search(rf"(?<!\S)from ({WORD_NUMBER}|\d+) to ({WORD_NUMBER}|\d+)(?!\S)", text)
    if change and any_phrase(text, ("change", "correct", "replace", "make", "update")):
        text = text[:change.start()] + change[2] + text[change.end():]
    span = re.search(r"(?<!\S)(\d+)\s*(?:to|or|ya|या|முதல்|-)\s*(\d+)(?!\S)", text)
    if span:
        return None, "unclear", tuple(dict.fromkeys(int(value) for value in span.groups()))
    if re.search(r"(?<!\S)\d+(?:\.\d+)?\s*(?:to|or|ya|या|முதல்|-)\s*\d+(?!\S)", text):
        return None, "unclear", ()
    if re.search(r"(?<!\S)[-−–—]\s*\d", utterance) or any_phrase(text, ("minus", "negative")):
        return None, "unclear", ()
    volume = []
    for match in SIZE_RE.finditer(text):
        size = canonical_size(match)
        if size.endswith(" litre") and size not in known_sizes:
            value = parse_number(match.group(1))
            if value is None:
                return None, "unclear", ()
            volume.append(value)
    if volume:
        return (volume[0], "litre", ()) if len(volume) == 1 else (None, "unclear", ())
    spoken_volume = re.search(rf"(?<!\S)({WORD_NUMBER})\s+(?:{VOLUME_WORD})(?!\S)", text)
    if spoken_volume:
        return parse_number(spoken_volume.group(1)), "litre", ()
    text = SIZE_RE.sub(" ", SKU_RE.sub(" ", text))
    text = re.sub(r"(?<!\S)do (?=i |you |we |they )", "", text)
    text = VERB_DO.sub(" ", text)
    matches = [parse_number(match.group()) for match in NUMBER_RE.finditer(text)]
    if matches and matches[0] is not None and (
        len(matches) == 1 or (len(set(matches)) == 1 and not any_phrase(text, ADD + ("and", "total", "each", "दोनों")))
    ):
        return matches[0], "pack", ()
    alternatives = tuple(dict.fromkeys(value for value in matches if value is not None and value > 0))
    if len(alternatives) > 1:
        # "2 से कुछ नहीं होगा, 10 piece कर दो" or "25 piece कर दो, 50 ज्यादा बोल दिया": one clause gives the instruction.
        clauses = [clause for clause in re.split(r"[,.।;!?]+|\s+(?:but|lekin|लेकिन|par|पर)\s+", utterance) if clause.strip()]
        instructed, unexplained = [], False
        for clause in clauses:
            folded = alias_text(clause)
            values = {parse_number(m.group()) for m in NUMBER_RE.finditer(VERB_DO.sub(" ", SIZE_RE.sub(" ", folded)))} - {None}
            if values and any_phrase(folded, ORDER_ACTIONS + CORRECTION) and not any_phrase(folded, NEGATED_COUNT):
                instructed.append(values)
            elif values and not any_phrase(folded, SET_ASIDE):
                unexplained = True
        if len(instructed) == 1 and len(instructed[0]) == 1 and not unexplained:
            return next(iter(instructed[0])), "pack", ()
    return None, "unclear" if matches else "pack", alternatives


CONTEXT_WORDS = set("""
    actually also and please can could you would i want need make set change replace send give me reduce update
    it that this ones same quantity qty instead now order pack packs packet packets piece pieces bottle bottles unit
    units pouches sachets from to more extra add increase decrease only the yes no ji haan han aur ke ka
    laga kar bhej bhejo de dijiye chahiye bhejna do please karo हाँ जी नहीं भेज भेजिए दे दीजिए का के
    चाहिए रखिए लगा लगाइए कर और पीस पैक इतने बस हां तो मुझे मेरे को उसके उसको वाली वाले भी दो hame hamko
    of those these them for with ok okay ठीक है hai theek thik इसके इसको इसका उसका वो ये वही उतने रख लिख दीजिये டஜன் பேக் பாக்கெட் கொடுங்கள் வேண்டும் அனுப்புங்கள் சரி
""".split())


def contextual_quantity(utterance):
    """A bare amount or deictic phrase can refer to the last product."""
    text = normalize(utterance)
    for phrases in LOCALE_PHRASES.values():
        for phrase in phrases:
            text = text.replace(normalize(phrase), " ")
    text = re.sub(r"^(?:that s|that is|this is) (?:the )?wrong quantity ", "", text)
    text = re.sub(r"^(?:(?:as|like) i (?:just )?(?:said|mentioned)|ठीक है|theek hai) ", "", text)
    text = VERB_DO.sub(" ", text)
    text = NUMBER_RE.sub(" ", text)
    return bool(text.strip() or normalize(utterance)) and set(text.split()) <= CONTEXT_WORDS


FILLER = set(normalize("""
    आप बोला बोले बोल कहा तो ना न ही भी हैं है था थे जी हाँ हां अरे यार भाई भैया बस अभी वो ये सब मैंने मैं मेरे मुझे को
    क्या नहीं ठीक लिख लो दो कर करो करने करना ऑर्डर चाहिए पीस पैक पैकेट बोतल वाला वाली इतने उतने दीजिए दे दीजिये रख
    bola bole bol kaha to na hi bhi hai hain tha the ji haan han arre are yaar bhai bhaiya bas ab abhi wo woh ye yeh
    sab maine main mere mujhe ko kya nahi nahin theek thik likh lo do kar karo karne karna dijiye de rakh wala wali
    please just only said i told you already ok okay sir madam so then right yes the a an put it down add make of
    for me my order pieces piece pack packs packet packets bottle bottles units unit that this same number
    wale wala chalo chalega chal se kaam jayega jaega ho hoga or ya या चलो चलेगा चल से काम जाएगा होगा वाले
    कुछ नहीं होगी ज़्यादा ज्यादा कम बहुत दिया गलत kuch hogi zyada jyada kam bahut diya galat wrong too many much
""").split())


SELF_WORDS = set(normalize("""
    मुझसे मुझ मुझे मैं मैंने मेरे हमसे हम mujhse mujhe mujse muche mujhi muj main mai mein mere humse hum
    me myself i mine
""").split())
SELF_FILLER = set(normalize("""
    से ही जी हाँ हां बात कीजिए करिए करो कर लीजिए बोलिए बोल रहा रही हूँ हूं हैं है
    se hi ji haan han baat kijiye kariye karo kar lijiye boliye bol raha rahi hoon hun hai it s its that is
    speaking talk to with please yes yeah
""").split())


def self_reference(text):
    """"मुझसे", "Muche", "मैं ही", "me" answering "who handles orders?" mean the speaker."""
    words = set(text.split())
    return bool(words & SELF_WORDS) and words <= SELF_WORDS | SELF_FILLER


def filler_only(utterance):
    """Every word besides the count is conversational filler, so the count answers the open question."""
    text = VERB_DO.sub(" ", alias_text(utterance))
    text = NUMBER_RE.sub(" ", text)
    return set(text.split()) <= FILLER | CONTEXT_WORDS


def equal_piece_count(utterance):
    clause = alias_text(re.split(r"[.!?।,]+\s*", utterance.rstrip(" .!?।,"))[-1])
    count = QUANTITY_EACH.search(clause) or REPEATED_EACH.search(clause)
    if not count or any_phrase(clause, BOXES + OPENING_HESITATION + ("guess", "लगभग")):
        return None
    value = parse_number(count[1])
    mentioned = {parse_number(m.group()) for m in NUMBER_RE.finditer(clause.replace("-", " "))}
    return value if mentioned == {value} else None


def paired_parachute_edits(utterance, parts, state, catalogue):
    """Resolve the two product families separately, including a quantity referring to a selected pack."""
    text = alias_text(utterance)
    selected = (state["pending"] or {}).get("sku")
    selected_advanced = selected and catalogue.products[selected].name.startswith("Parachute Advansed")
    if len(parts) != 2 or not (contains(text, "parachute") and (selected_advanced or any_phrase(text, ADVANSED_TERMS))):
        return ()
    if any_phrase(text, OPENING_HESITATION + ("or", "या")):
        return ()
    edits = {}
    for part in parts:
        segment = alias_text(part)
        if any_phrase(segment, ADVANSED_TERMS + ("jasmine", "aloe", "aloe vera")):
            family = "Parachute Advansed"
            reference = f"{family} {part}"
        elif contains(segment, "parachute") or any_phrase(segment, REGULAR_PARACHUTE):
            # Keep a separate named product such as hair cream out of this pair.
            products, _ = match_products(catalogue, part)
            if products and all("Coconut Oil" not in product.name for product in products):
                return ()
            family = "Parachute Coconut Oil"
            reference = f"{family} {part}"
        elif selected and contextual_quantity(part):
            product = catalogue.products[selected]
            if product.name == "Parachute Coconut Oil":
                family = "Parachute Coconut Oil"
            elif product.name.startswith("Parachute Advansed"):
                family = "Parachute Advansed"
            else:
                return ()
            reference = product.sku
        else:
            return ()
        if family in edits:
            return ()
        products, _ = match_products(catalogue, reference)
        quantity, unit, alternatives = quantities(part, {product.pack for product in products})
        edits[family] = Edit(reference, quantity, unit, alternatives=alternatives)
    return tuple(edits.values())


def explicit_locale(text):
    return next((locale for locale, phrases in LOCALE_PHRASES.items() if any_phrase(text, phrases)), None)


def switch_only(text):
    return any(
        text == normalize(phrase)
        for phrases in LOCALE_PHRASES.values()
        for phrase in phrases
    )


CATALOGUE_WORDS = set("""
    parachute saffola livon set wet nihar naturals coconut oil oils advansed advanced advance jasmine aloe vera gold
    active oats masala honey peanut butter serum hair gel cream deodorant deo ml litre liter litres liters l kg g gm
    gram grams piece pieces pack packs packet packets bottle bottles box boxes marico unit units
""".split())
HINGLISH = set("""
    haan han ha ji nahi nahin kya hai hain ka ke ki mein me de do dijiye chahiye kar karo karna bhej bhejo aur bhi
    wala wali wale kitna kitne kaun kaunse konse koi sab abhi kal theek thik accha achha bolo boliye bolie mujhe mera
    mere hum aap tum yeh woh ye wo se par pe ko tak baad pehle zyada jyada kam bahut samaan saman maal laga dena
    lena rakh daal dal bata batao milega chal raha rahi tha thi hoga hogi lo le diya liya hua hui wahi vahi bas ek
""".split())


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
        words = [word for word in alias_text(text).split()
                 if not word.replace(".", "").isdigit() and word not in CATALOGUE_WORDS]
        if len(words) >= 3 and all(word.isascii() for word in words) and not set(words) & HINGLISH:
            return "en-IN"
        if any_phrase(text, ("actually", "could you", "can you", "can i", "i m", "i am", "make that",
                             "please", "i need", "i want", "instead", "what is", "what s", "tomorrow",
                             "how much", "how many", "give me", "do you have", "which", "what", "send me",
                             "the price", "the rate")):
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


QUESTION_WORDS = ("कौन", "kaun", "konsa", "kaunsa", "konse", "which", "what", "क्या", "kya", "kitna", "कितना",
                  "कितने", "how", "available", "उपलब्ध")
MISSED_QUESTION = ("पूछा था", "puchha tha", "pucha tha", "poocha tha", "i asked", "i had asked", "mera sawal",
                   "मेरा सवाल", "मेरे सवाल", "jawab nahi", "जवाब नहीं", "answer my question", "didn't answer")


def split_followup(utterance):
    """Separate an order from a question asked in the same breath: "Aloe Vera 15 piece. कौन सा दूसरा होगा?"."""
    sentences = [part.strip() for part in re.split(r"(?<=[.?!।])\s+", utterance.strip()) if part.strip()]
    if len(sentences) < 2:
        return utterance, ""
    def asks(sentence):
        return sentence.endswith(("?", "？")) or (
            any_phrase(normalize(sentence), QUESTION_WORDS) and not re.search(r"\d", sentence))
    questions = [sentence for sentence in sentences if asks(sentence)]
    orders = [sentence for sentence in sentences if sentence not in questions]
    if not questions or not any(re.search(r"\d", sentence) for sentence in orders):
        return utterance, ""
    return " ".join(orders), questions[-1]


def rule_turn(utterance, state, catalogue, *, speech_locale=None):
    if state["phase"] == "shop":
        order_text, followup = split_followup(utterance)
        if followup:
            base = rule_turn(order_text, state, catalogue, speech_locale=speech_locale)
            if base.intent == "edit":
                return Turn(base.intent, base.locale, base.edits, base.explicit_language, base.source,
                            base.budget_paise, followup)
    text = normalize(utterance)
    current = state["locale"]
    question = any(mark in utterance for mark in ("?", "？", "؟"))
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
    if any_phrase(text, WHO_QUESTION):
        return turn("identity_question")
    if state["phase"] == "shop" and any_phrase(text, MISSED_QUESTION) and not re.search(r"\d", text):
        return turn("missed_question")
    if state["phase"] == "shop":
        numbers = [m for m in NUMBER_RE.finditer(SIZE_RE.sub(" ", alias_text(utterance)))]
        asks = question or any_phrase(text, ("kitna", "कितना", "कितने", "how much", "what", "क्या", "बताओ", "बताइए"))
        if any_phrase(text, BASKET_QUESTION):
            return turn("basket_question")
        if any_phrase(text, TOTAL_QUESTION) and asks and not numbers:
            return turn("total_question")
        detected, reference = match_products(catalogue, utterance)
        pack_question = reference and any_phrase(text, PACK_WORDS)
        if any_phrase(text, DEMAND + BESTSELLER) and not numbers and not any_phrase(text, STRONG_PRICE) and not any_phrase(text, ORDER_ACTIONS[:4]):
            return turn("demand")
        brand_named = any(contains(text, form) for form in BRAND_FORMS)
        category, _ = category_of(text)
        if ((question or any_phrase(text, STOCK_QUESTION)) and not pack_question
                and any_phrase(text, CATALOGUE_BROWSE + OTHER_COMPANIES)):
            return turn("browse")
        if category and not brand_named and not numbers and not pack_question and any_phrase(text, BROWSE_CUES):
            return turn("browse")
        if (not reference and not numbers and any_phrase(text, OIL_WORDS)
                and any_phrase(text, ORDER_ACTIONS + ("some", "कुछ", "थोड़ा"))):
            return turn("browse")
        if (reference and any_phrase(text, PRODUCT_ABOUT) and not numbers
                and not any_phrase(text, STRONG_PRICE + STOCK_WORDS + PACK_WORDS + ("how much", "kitna", "कितना"))):
            return turn("product_question", (Edit(utterance),))
        if state.get("offer") and any_phrase(text, OFFER_REFUSAL) and not any_phrase(text, ORDER_ACTIONS):
            return turn("skip_offer")
        if state.get("offer") and not numbers and not question and any_phrase(text, TAKE_OFFER):
            return turn("affirm")
    if text in {"no", "nope", "nahi", "nahin", "नहीं", "இல்லை"} or any_phrase(text, DECLINE):
        return turn("decline")
    if any_phrase(text, HOLD_ORDER) and not any_phrase(text, ("don't want to spend", "do not want to spend")):
        return turn("hold_order")
    if text in PERMISSION_ONLY or HINDI_INVITATION.fullmatch(text):
        if question:
            return turn("unclear")
        if state["phase"] == "verify" and text.split()[0] in {"हाँ", "हां", "हा", "haan", "han", "ji"}:
            return turn("affirm")
        if state["phase"] == "permission":
            return turn("permission_granted")
        return turn("continue" if state["phase"] == "shop" else "unclear")
    short_ji = text in {"ji", "jee", "gee", "जी", "ji ji", "जी जी", "जी जी हाँ"}
    affirmation = text in AFFIRM or is_affirmation(text) or (
        short_ji and (state["phase"] in {"verify", "permission"} or bool(state["summary"])))
    if state["phase"] == "shop" and state["basket"] and explicit_confirmation(text, question):
        return turn("affirm")
    if affirmation and question:
        return turn("summary" if state["phase"] == "shop" and state["basket"] else "unclear")
    if affirmation or (state["phase"] in {"verify", "permission", "shop"} and text in ACKNOWLEDGEMENT):
        return turn("affirm")
    if (text in {"हाजी", "haji", "હાજી"} and current == "hi-IN" and not question
            and (state["phase"] in {"verify", "permission"} or state.get("offer"))):
        return turn("affirm")
    direct_identity = not question and not any_phrase(text, OPENING_HESITATION + CONDITIONS)
    if direct_identity and (ORDER_HANDLER.search(text) or any_phrase(text, IDENTITY_STATEMENTS)) and not any_phrase(text, ORDER_ACTIONS):
        return turn("identity")
    if state["phase"] == "verify":
        introduced_store = (
            state.get("contact_store") and contains(text, state["contact_store"])
            and any_phrase(text, ("this is", "speaking for", "i handle orders for", "haan", "हाँ", "ஆம்"))
        )
        if direct_identity and (text in IDENTITY_ONLY or introduced_store or SELF_HANDLER.fullmatch(text)
                                or self_reference(text)):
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
    if any_phrase(text, ("discount", "scheme", "schemes", "स्कीम", "छूट", "தள்ளுபடி")) or (
        any_phrase(text, OFFER_QUESTION) and (question or any_phrase(text, ("any", "koi", "कोई", "kya", "क्या", "chal", "चल")))
    ):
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

    if state["phase"] == "shop" and not question and not match_products(catalogue, utterance)[1]:
        if len(state.get("paired_order", ())) == 2 or (not state.get("paired_order") and len(state["basket"]) == 2):
            value = equal_piece_count(utterance)
            if value:
                if state.get("paired_order"):
                    return turn("paired_quantity", (Edit(quantity=value),))
                return turn("edit", tuple(Edit(sku, value) for sku in state["basket"]))

    parts = [part.strip() for part in re.split(r",\s*also\s+|\s+(?:and|aur|और|மேலும்|also)\s+|;+", utterance, flags=re.I) if part.strip()]
    listed = [part.strip(" .।") for part in re.split(r",\s*|\s+(?:and|aur|और|மேலும்|also)\s+|;+", utterance, flags=re.I)]
    listed = [part for part in listed if part]
    if len(listed) > len(parts) and all(match_products(catalogue, part)[1] for part in listed):
        # "Aloe Vera 50 piece, Jasmine 50 piece, Coconut Oil 25 piece" lists one line per comma.
        parts = listed
    if len(parts) > 1:
        # Drop a restarted fragment ("Parachute Advance Aloe, ... Aloe Vera 50 piece") that names the same product.
        counted = [set(p.sku for p in match_products(catalogue, part)[0]) for part in parts
                   if quantities(part, {product.pack for product in catalogue.products.values()})[0] is not None]
        parts = [part for part in parts if quantities(part, {product.pack for product in catalogue.products.values()})[0]
                 is not None or not any(set(p.sku for p in match_products(catalogue, part)[0]) >= seen and seen
                                        for seen in counted)]
    if len(parts) > 8:
        return turn("unclear")
    if state["phase"] in {"permission", "shop"} and not any_phrase(text, PRICE + STOCK_QUESTION):
        if (any_phrase(text, ("or", "या")) and contains(text, "parachute") and any_phrase(text, ADVANSED_TERMS)
                and any_phrase(text, REGULAR_PARACHUTE)):
            return turn("paired_choice")
        if not question and (wants_order or state.get("paired_order")):
            pair = paired_parachute_edits(utterance, parts, state, catalogue)
            if pair:
                return turn("paired_order", pair)
    if len(parts) <= 1 or not all(match_products(catalogue, part)[1] for part in parts):
        parts = [utterance]
    edits = []
    for part in parts:
        segment = alias_text(part)
        detected, reference = match_products(catalogue, part)
        scope = detected or list(catalogue.products.values())
        quantity, unit, alternatives = quantities(part, {p.pack for p in scope})
        operation = "remove" if any_phrase(segment, REMOVE) and reference else "set"
        if any_phrase(segment, ("more", "extra", "aur badha", "और बढ़ा")) and unit == "pack":
            operation = "add"
        if (reference or quantity is not None or unit != "pack") and (
            reference or state["focus"] or state["pending"] or any_phrase(segment, ORDER)
        ):
            answering_count = (
                bool((state["pending"] or {}).get("sku") or state["focus"])
                and (state["pending"] or {}).get("kind") != "callback"
                and not any_phrase(segment, NEGATED_COUNT + HOLD_ORDER + CONDITIONS)
                and filler_only(part)
            )
            if (not reference and unit == "pack" and quantity is not None
                    and not contextual_quantity(part) and not answering_count):
                return turn("unclear")
            edits.append(Edit(part if reference else "", quantity, unit, operation, alternatives))

    stock_question = any_phrase(text, STOCK_QUESTION) or (any_phrase(text, STOCK_WORDS) and not any_phrase(text, REORDER) and (
        question or any_phrase(text, ("how much", "how many", "kitna", "कितना", "कितने"))))
    if any_phrase(text, STRONG_PRICE) or (any_phrase(text, PRICE) and not stock_question):
        return turn("quote", tuple(edits))
    if any_phrase(text, PACK_OPTIONS) or stock_question:
        return turn("discover", tuple(edits))
    if any_phrase(text, REORDER) and not any(edit.quantity is not None or edit.operation == "remove" for edit in edits):
        if edits or any_phrase(text, RECOMMEND):
            return turn("recommend", tuple(edits))
        return turn("needs")
    pending_kind = (state["pending"] or {}).get("kind")
    awaiting_quantity = pending_kind in {"quantity", "stock", "product"}
    bare_quantity = bool(state["focus"] or awaiting_quantity) and (contextual_quantity(utterance) or (
        (state["pending"] or {}).get("kind") != "callback" and filler_only(utterance)
        and not any_phrase(text, NEGATED_COUNT + HOLD_ORDER + CONDITIONS)))
    named_count = state["phase"] == "shop" and any(edit.product and edit.quantity for edit in edits)
    if edits and (wants_order or bare_quantity or named_count or (awaiting_quantity and any(edit.product for edit in edits))):
        return turn("edit", tuple(edits))
    if edits:
        return turn("discover", tuple(edits))
    if explicit:
        return turn("language")
    return turn("unknown")
