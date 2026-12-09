"""Localized dialogue for verified facts and call transitions."""

from .catalogue import rupees


MESSAGES = {
    "verify": (
        "Hello! I’m Marico’s automated order assistant. Am I speaking with someone who handles orders for {store}?",
        "नमस्ते! मैं Marico का ऑर्डर सहायक हूँ। क्या मैं {store} के ऑर्डर संभालने वाले व्यक्ति से बात कर रहा हूँ?",
        "வணக்கம்! நான் Marico நிறுவனத்தின் தானியங்கி ஆர்டர் உதவியாளர். {store} கடையில் ஆர்டர் செய்பவருடன் பேசுகிறேனா?",
    ),
    "permission": (
        "Thanks. Is now a good time to talk about replenishing your stock?",
        "धन्यवाद। क्या अभी स्टॉक के ऑर्डर के लिए बात कर सकते हैं?",
        "நன்றி. கடைக்குத் தேவையான சரக்கைப் பற்றி இப்போது பேசலாமா?",
    ),
    "language_offer": (
        "We have {language} as your preference. Would you like to continue in English or Hindi, or have a person call you in {language}?",
        "आपकी पसंदीदा भाषा {language} है। क्या अंग्रेज़ी या हिंदी में बात करें, या {language} में किसी प्रतिनिधि से बात करना चाहेंगे?",
        "உங்கள் விருப்ப மொழி {language}. ஆங்கிலம் அல்லது இந்தியில் பேசலாமா? அல்லது {language} பேசும் ஒருவரை அழைக்கச் சொல்லவா?",
    ),
    "needs": (
        "What are you running low on today?",
        "बताइए, आज किस सामान का स्टॉक कम है?",
        "இன்று எந்தப் பொருளின் இருப்பு குறைவாக உள்ளது?",
    ),
    "verify_again": (
        "Could you confirm whether you handle orders for {store}?",
        "क्या आप {store} के ऑर्डर संभालते हैं?",
        "{store} கடையில் ஆர்டர் செய்வது நீங்களா?",
    ),
    "permission_again": (
        "Is now a convenient time, or would you prefer a callback?",
        "क्या अभी बात कर सकते हैं, या बाद में कॉल करूँ?",
        "இப்போது பேசலாமா? அல்லது பிறகு அழைக்கலாமா?",
    ),
    "wrong": (
        "Thanks for letting me know. I’ll end the call here.",
        "बताने के लिए धन्यवाद। मैं कॉल यहीं समाप्त करता हूँ।",
        "தெரிவித்ததற்கு நன்றி. இந்த அழைப்பை இத்துடன் முடிக்கிறேன்.",
    ),
    "opt_out": (
        "I’ve recorded your preference. We’ll stop these calls to this contact.",
        "आपकी पसंद दर्ज कर ली है। इस नंबर पर आगे ऐसे कॉल नहीं आएँगे।",
        "உங்கள் விருப்பத்தைப் பதிவு செய்துவிட்டேன். இந்த எண்ணுக்கு இனி இதுபோன்ற அழைப்புகள் வராது.",
    ),
    "busy": (
        "Of course. What day and time would be convenient for a callback?",
        "ज़रूर। दोबारा कॉल करने के लिए कौन सा दिन और समय ठीक रहेगा?",
        "நிச்சயமாக. மீண்டும் அழைக்க எந்த நாளும் நேரமும் வசதியாக இருக்கும்?",
    ),
    "callback": (
        "I’ve noted your callback for {when} India time. Thanks for your time.",
        "{when} भारत के समय पर आपका कॉलबैक दर्ज कर लिया है। धन्यवाद।",
        "இந்திய நேரப்படி {when} மீண்டும் அழைக்கப் பதிவு செய்துள்ளேன். நன்றி.",
    ),
    "close": (
        "Understood. Thanks for your time.",
        "ठीक है। समय देने के लिए धन्यवाद।",
        "சரி. உங்கள் நேரத்திற்கு நன்றி.",
    ),
    "human": (
        "I’ve recorded a request for a sales representative to follow up.",
        "मैंने सेल्स प्रतिनिधि से बात कराने का अनुरोध दर्ज कर दिया है।",
        "விற்பனைப் பிரதிநிதி உங்களைத் தொடர்புகொள்ளக் கோரிக்கை பதிவு செய்துள்ளேன்.",
    ),
    "complaint": (
        "I’m sorry there was an issue with the delivery. I’ve recorded it for a sales representative to follow up.",
        "डिलीवरी में दिक्कत हुई, उसके लिए खेद है। मैंने इसे सेल्स प्रतिनिधि के लिए दर्ज कर लिया है।",
        "விநியோகத்தில் சிக்கல் ஏற்பட்டதற்கு வருந்துகிறேன். விற்பனைப் பிரதிநிதி கவனிக்கப் புகாரைப் பதிவு செய்துள்ளேன்.",
    ),
    "insight": (
        "Thanks for sharing what you’re seeing in the market. I’ve made a note. Have a good day.",
        "बाज़ार की जानकारी साझा करने के लिए धन्यवाद। मैंने नोट कर लिया है।",
        "சந்தைத் தகவலை பகிர்ந்ததற்கு நன்றி. அதை பதிவு செய்துள்ளேன்.",
    ),
    "discount": (
        "I can quote the distributor billing price on file. Would you like a representative to review the discount request?",
        "मैं दर्ज डिस्ट्रीब्यूटर बिलिंग रेट बता सकता हूँ। क्या छूट के बारे में सेल्स प्रतिनिधि से बात करना चाहेंगे?",
        "பதிவில் உள்ள விநியோகஸ்தர் விலையைச் சொல்ல முடியும். தள்ளுபடி பற்றி விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "language": (
        "Of course, we can continue in English.",
        "ज़रूर, हम हिंदी में बात कर सकते हैं।",
        "நிச்சயமாக, தமிழில் தொடரலாம்.",
    ),
    "clarify": (
        "Could you say the product, pack size and quantity again?",
        "उत्पाद का नाम, पैक का साइज़ और संख्या फिर से बताएँगे?",
        "பொருள் பெயர், பேக் அளவு, எண்ணிக்கை ஆகியவற்றை மீண்டும் சொல்ல முடியுமா?",
    ),
    "hold_order": (
        "I’ve paused checkout. Tell me what to change, or say if you want to cancel the order.",
        "मैंने ऑर्डर रोक दिया है। बताइए क्या बदलना है, या क्या पूरा ऑर्डर रद्द करना है?",
        "ஆர்டரைத் தற்காலிகமாக நிறுத்தியுள்ளேன். என்ன மாற்ற வேண்டும் அல்லது ரத்து செய்ய வேண்டுமா என்று சொல்லுங்கள்.",
    ),
    "conditional_order": (
        "I’ve paused the order because I can’t verify that condition here. Would you like a sales representative to follow up?",
        "मैंने ऑर्डर रोक दिया है क्योंकि इस शर्त की पुष्टि यहाँ नहीं हो सकती। क्या सेल्स प्रतिनिधि आपसे बात करें?",
        "அந்த நிபந்தனையை இங்கே உறுதி செய்ய முடியாததால் ஆர்டரை நிறுத்தியுள்ளேன். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "condition_hold": (
        "The order is still on hold. I can ask a representative to check the condition. To proceed without it, say ‘continue without that condition’.",
        "ऑर्डर अभी रुका है। प्रतिनिधि से शर्त की जाँच करा सकते हैं। बिना शर्त आगे बढ़ने के लिए कहें ‘उस शर्त के बिना आगे बढ़ें’।",
        "ஆர்டர் இன்னும் நிறுத்தப்பட்டுள்ளது. பிரதிநிதி நிபந்தனையைச் சரிபார்க்கலாம். நிபந்தனை இல்லாமல் தொடர ‘அந்த நிபந்தனை இல்லாமல் தொடருங்கள்’ என்று சொல்லுங்கள்.",
    ),
    "repeat_request": (
        "Understood. Please tell me the product, pack and quantity you want to order now.",
        "ठीक है। अब उत्पाद, पैक साइज़ और संख्या फिर से बताइए।",
        "சரி. இப்போது வேண்டிய பொருள், பேக் அளவு, எண்ணிக்கையை மீண்டும் சொல்லுங்கள்.",
    ),
    "shelf_stock": (
        "Understood. Do you want to top up today? If so, how many packs would you like?",
        "समझ गया। क्या आज स्टॉक भरना है? अगर हाँ, तो कितने पैक चाहिए?",
        "புரிந்தது. இன்று கூடுதல் சரக்கு வேண்டுமா? வேண்டுமென்றால் எத்தனை பேக் வேண்டும்?",
    ),
    "budget_ask": (
        "What’s the maximum total in rupees for this basket?",
        "इस ऑर्डर का ज़्यादा से ज़्यादा बजट कितने रुपये है?",
        "இந்த ஆர்டரின் அதிகபட்ச பட்ஜெட் எத்தனை ரூபாய்?",
    ),
    "budget_set": (
        "I’ll keep the order within {budget} rupees.",
        "मैं ऑर्डर {budget} रुपये के अंदर रखूँगा।",
        "ஆர்டரை {budget} ரூபாய்க்குள் வைத்துக்கொள்கிறேன்.",
    ),
    "budget_exceeded": (
        "That basket totals {total} rupees, above your {budget} rupee limit. What quantity or item would you like to change?",
        "यह ऑर्डर {total} रुपये का है, जो {budget} रुपये के बजट से ज़्यादा है। कौन सा सामान या संख्या बदलना चाहेंगे?",
        "இந்த ஆர்டர் {total} ரூபாய். உங்கள் {budget} ரூபாய் வரம்பை மீறுகிறது. எந்தப் பொருளை அல்லது எண்ணிக்கையை மாற்ற விரும்புகிறீர்கள்?",
    ),
    "product_information": (
        "Use the current pack label for ingredients, allergens or expiry. I don’t have those details here. Would you like a sales representative to follow up?",
        "सामग्री, एलर्जी या एक्सपायरी के लिए मौजूदा पैक का लेबल देखें। क्या सेल्स प्रतिनिधि आपसे बात करें?",
        "பொருட்கள், ஒவ்வாமை அல்லது காலாவதி விவரங்களுக்கு தற்போதைய பேக் லேபிளைப் பாருங்கள். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "service_question": (
        "A sales representative can check delivery, order status or credit. Would you like them to follow up?",
        "डिलीवरी, ऑर्डर की स्थिति या उधार की जानकारी सेल्स प्रतिनिधि देख सकते हैं। क्या वे आपसे संपर्क करें?",
        "விநியோகம், ஆர்டர் நிலை அல்லது கடன் குறித்து விற்பனைப் பிரதிநிதி சரிபார்க்கலாம். அவர் தொடர்புகொள்ளட்டுமா?",
    ),
    "margin_question": (
        "I can quote the distributor billing price and printed MRP. Your margin depends on your actual selling price and costs. Would you like a sales representative to help compare packs or commercial terms?",
        "मैं बिलिंग रेट और छपा MRP बता सकता हूँ। मार्जिन आपकी असली बिक्री कीमत और लागत पर निर्भर है। क्या पैक या शर्तों की तुलना के लिए सेल्स प्रतिनिधि से बात करना चाहेंगे?",
        "விநியோகஸ்தர் விலையையும் அச்சிடப்பட்ட MRP-யையும் சொல்ல முடியும். லாபம் உங்கள் விற்பனை விலையையும் செலவையும் பொறுத்தது. ஒப்பிட பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "message_question": (
        "I can quote prices on this call. Would you like a sales representative to follow up about your messaging preference?",
        "मैं इस कॉल पर कीमत बता सकता हूँ। संदेश पाने की आपकी पसंद के बारे में क्या सेल्स प्रतिनिधि संपर्क करें?",
        "இந்த அழைப்பில் விலைகளைச் சொல்ல முடியும். செய்தி அனுப்பும் விருப்பம் குறித்து விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "repeat_named_product": (
        "I can look up the last quantity for an individual product. Which product and pack would you like to repeat?",
        "किसी एक उत्पाद की पिछली संख्या देख सकता हूँ। कौन सा उत्पाद और पैक फिर से चाहिए?",
        "ஒரு பொருளின் முந்தைய எண்ணிக்கையைப் பார்க்க முடியும். எந்தப் பொருள், பேக் மீண்டும் வேண்டும்?",
    ),
    "split_order": (
        "I need to clarify one or more items, so I left the basket as it was. Please give me one product, pack size and quantity at a time.",
        "कुछ सामान की जानकारी स्पष्ट नहीं है, इसलिए ऑर्डर में बदलाव नहीं किया। एक बार में एक उत्पाद, पैक साइज़ और संख्या बताइए।",
        "சில பொருட்களின் விவரங்கள் தெளிவாக இல்லை. ஆர்டரை மாற்றவில்லை. ஒவ்வொரு பொருளின் பெயர், பேக் அளவு, எண்ணிக்கையைத் தனித்தனியாகச் சொல்லுங்கள்.",
    ),
    "unknown": (
        "I can help with catalogue packs, billing prices, stock and order quantities. Would you like a sales representative to follow up?",
        "मैं पैक, बिलिंग रेट, उपलब्ध स्टॉक और ऑर्डर की संख्या बता सकता हूँ। क्या सेल्स प्रतिनिधि से बात करना चाहेंगे?",
        "பேக், விலை, இருப்பு, ஆர்டர் எண்ணிக்கை ஆகியவற்றில் உதவ முடியும். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "choose": (
        "Which pack did you mean? I have {options}.",
        "कौन सा पैक चाहिए? मेरे पास ये विकल्प हैं। {options}।",
        "எந்தப் பேக் வேண்டும்? {options} ஆகியவை உள்ளன.",
    ),
    "quantity": (
        "How many sellable units of {product} would you like?",
        "{product} के कितने पैक चाहिए?",
        "{product} எத்தனை பேக் வேண்டும்?",
    ),
    "box": (
        "How many individual units does that come to? I don’t have a confirmed box size for this item.",
        "कुल कितने पीस होंगे? इस सामान के एक बॉक्स में कितने पीस हैं, इसकी पक्की जानकारी मेरे पास नहीं है।",
        "மொத்தம் எத்தனை தனிப் பேக்குகள் வேண்டும்? ஒரு பெட்டியில் எத்தனை பேக் என்று உறுதியான தகவல் இல்லை.",
    ),
    "too_many": (
        "Your distributor has {available} units of {product}. How many would you like within that limit?",
        "आपके डिस्ट्रीब्यूटर के पास {product} के {available} पैक हैं। इनमें से कितने चाहिए?",
        "உங்கள் விநியோகஸ்தரிடம் {product} மொத்தம் {available} பேக் உள்ளது. இதில் எத்தனை வேண்டும்?",
    ),
    "stock_changed": (
        "Stock changed while we were talking, so I removed these lines. Current units available: {items}.",
        "बात करते समय स्टॉक बदल गया, इसलिए ये लाइनें हटा दी हैं। अभी उपलब्ध पैक हैं। {items}।",
        "பேசிக்கொண்டிருந்தபோது இருப்பு மாறியதால் சில பொருட்களை நீக்கினேன். தற்போதைய இருப்பு {items}.",
    ),
    "out": (
        "{product} is currently out of stock with your distributor.",
        "अभी आपके डिस्ट्रीब्यूटर के पास {product} स्टॉक में नहीं है।",
        "உங்கள் விநியோகஸ்தரிடம் தற்போது {product} இருப்பு இல்லை.",
    ),
    "alternative": (
        "Would {product} at {price} rupees per pack work for you?",
        "क्या {product}, {price} रुपये प्रति पैक में आपके काम आएगा?",
        "{product} ஒரு பேக் {price} ரூபாய். அது உங்களுக்கு சரியாக இருக்குமா?",
    ),
    "no_larger": (
        "Your distributor has no larger pack of this product in stock. Would you like to continue with the current pack?",
        "आपके डिस्ट्रीब्यूटर के पास इसका बड़ा पैक उपलब्ध नहीं है। क्या इसी पैक में आगे बढ़ें?",
        "இந்தப் பொருளின் பெரிய பேக் இருப்பில் இல்லை. தற்போதைய பேக் போதுமா?",
    ),
    "price": (
        "{product} is {price} rupees per sellable unit at distributor billing price. The printed MRP is {mrp} rupees. Your distributor has {available} units.",
        "{product} का डिस्ट्रीब्यूटर बिलिंग रेट {price} रुपये प्रति पैक है। छपा MRP {mrp} रुपये है। अभी {available} पैक उपलब्ध हैं।",
        "{product} விநியோகஸ்தர் விலை ஒரு பேக்குக்கு {price} ரூபாய். அச்சிடப்பட்ட MRP {mrp} ரூபாய். {available} பேக் இருப்பில் உள்ளது.",
    ),
    "catalogue": (
        "{product} is in the catalogue as {unit}. Your distributor currently has {available} units. What quantity works for you?",
        "{product} कैटलॉग में {unit} में है। आपके डिस्ट्रीब्यूटर के पास अभी {available} हैं। कितने चाहिए?",
        "{product} பட்டியலில் {unit} என உள்ளது. உங்கள் விநியோகஸ்தரிடம் {available} பேக் உள்ளது. எத்தனை வேண்டும்?",
    ),
    "prior": (
        "Last time you took {last} of {product}. Based on that order, would {quantity} work for you this time?",
        "पिछली बार आपने {product} के {last} लिए थे। क्या इस बार {quantity} ठीक रहेंगे?",
        "கடந்த முறை {product} {last} வாங்கினீர்கள். இப்போது {quantity} போதுமா?",
    ),
    "no_recommendation": (
        "I can look up a specific product. What pack are you looking for?",
        "मैं कोई ख़ास उत्पाद देख सकता हूँ। कौन सा पैक ढूँढ रहे हैं?",
        "நீங்கள் கேட்கும் பொருளைப் பார்க்க முடியும். எந்தப் பேக் தேவை?",
    ),
    "trial": (
        "Would you like to try {quantity} of {product} at {price} rupees each?",
        "क्या {product} के {quantity} पैक ट्रायल के लिए लेना चाहेंगे? बिलिंग रेट {price} रुपये प्रति पैक है।",
        "{product} {quantity} பேக் முயற்சி செய்ய விரும்புகிறீர்களா? ஒரு பேக் {price} ரூபாய்.",
    ),
    "line": (
        "{quantity} {unit} of {product}",
        "{product} के {quantity} {unit}",
        "{product} {quantity} {unit}",
    ),
    "readback": (
        "Here’s your order. {lines}. Total at distributor billing price is {total} rupees. Should I place the order?",
        "आपका ऑर्डर है। {lines}। डिस्ट्रीब्यूटर बिलिंग रेट पर कुल {total} रुपये हैं। क्या मैं ऑर्डर लगा दूँ?",
        "உங்கள் ஆர்டர். {lines}. விநியோகஸ்தர் விலையில் மொத்தம் {total} ரூபாய். ஆர்டர் செய்யலாமா?",
    ),
    "empty": (
        "The basket is empty. What would you like to order?",
        "अभी कोई सामान नहीं है। क्या ऑर्डर करना चाहेंगे?",
        "ஆர்டர் பட்டியல் காலியாக உள்ளது. என்ன வாங்க விரும்புகிறீர்கள்?",
    ),
    "confirmed": (
        "Thanks. Your order for {total} rupees has been captured.",
        "धन्यवाद। आपका {total} रुपये का ऑर्डर दर्ज हो गया है।",
        "நன்றி. {total} ரூபாய்க்கான உங்கள் ஆர்டர் பதிவு செய்யப்பட்டுள்ளது.",
    ),
}

UNIT_NAMES = {
    "piece": ("pieces", "पीस", "பீஸ்"),
    "sachet": ("sachets", "सैशे", "சாசே"),
    "1-litre pack": ("one-litre packs", "एक लीटर के पैक", "ஒரு லிட்டர் பேக்"),
    "5-litre pack": ("five-litre packs", "पाँच लीटर के पैक", "ஐந்து லிட்டர் பேக்"),
}
INDEX = {"en-IN": 0, "hi-IN": 1, "ta-IN": 2}
PACK_LABELS = {
    "hi-IN": {"ml": "मिलीलीटर", "litre": "लीटर", "g": "ग्राम", "kg": "किलो"},
    "ta-IN": {"ml": "மில்லி லிட்டர்", "litre": "லிட்டர்", "g": "கிராம்", "kg": "கிலோ"},
}


def say(locale, key, **fields):
    return MESSAGES[key][INDEX[locale]].format(**fields)


def spoken_product(locale, product, *, with_pack=True):
    if not with_pack:
        return product.name
    size, unit = product.pack.split()
    unit = PACK_LABELS.get(locale, {}).get(unit, unit)
    return f"{product.name} {size} {unit}"


def spoken_unit(locale, product):
    return UNIT_NAMES.get(product.unit, ("packs", "पैक", "பேக்"))[INDEX[locale]]


def pretty_invoice(catalogue, basket, locale):
    phrases = [
        say(locale, "line", quantity=qty, unit=spoken_unit(locale, catalogue.products[sku]),
            product=spoken_product(locale, catalogue.products[sku]))
        for sku, qty in basket.items()
    ]
    total = sum(catalogue.products[sku].price * qty for sku, qty in basket.items())
    return say(locale, "readback", lines=". ".join(phrases), total=rupees(total))
