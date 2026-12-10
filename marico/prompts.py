"""Localized dialogue for verified facts and call transitions.

Every reply is polite and hands the turn back with one clear question, so the
retailer always knows what the assistant needs next.
"""

from .catalogue import rupees


MESSAGES = {
    "verify": (
        "Hello, this is Marico’s automated order assistant. Am I speaking with the person who handles orders for {store}?",
        "नमस्ते जी, मैं Marico का ऑर्डर सहायक बोल रहा हूँ। क्या आप {store} के ऑर्डर देखते हैं?",
        "வணக்கம்! நான் Marico நிறுவனத்தின் தானியங்கி ஆர்டர் உதவியாளர். {store} கடையில் ஆர்டர் செய்பவருடன் பேசுகிறேனா?",
    ),
    "permission": (
        "Thank you. Do you have a minute to talk about your stock?",
        "धन्यवाद जी। क्या अभी स्टॉक के बारे में एक मिनट बात कर सकते हैं?",
        "நன்றி. கடைக்குத் தேவையான சரக்கைப் பற்றி இப்போது ஒரு நிமிடம் பேசலாமா?",
    ),
    "language_offer": (
        "We have {language} as your preferred language. Would you like to continue in English or Hindi, or shall I ask a colleague to call you in {language}?",
        "आपकी पसंदीदा भाषा {language} है। क्या हम अंग्रेज़ी या हिंदी में बात करें, या {language} में हमारे प्रतिनिधि आपको कॉल करें?",
        "உங்கள் விருப்ப மொழி {language}. ஆங்கிலம் அல்லது இந்தியில் பேசலாமா? அல்லது {language} பேசும் ஒருவரை அழைக்கச் சொல்லவா?",
    ),
    "needs": (
        "Please tell me, what are you running low on today?",
        "जी, बताइए। आज किस सामान का स्टॉक कम है?",
        "சொல்லுங்கள், இன்று எந்தப் பொருளின் இருப்பு குறைவாக உள்ளது?",
    ),
    "needs_example": (
        "Of course. Which product would you like me to check for you?",
        "जी ज़रूर। बताइए, आपके लिए कौन सा सामान देखूँ?",
        "நிச்சயமாக. எந்தப் பொருளைப் பார்க்க வேண்டும் என்று சொல்லுங்கள்.",
    ),
    "verify_again": (
        "Sorry, just to confirm, do you handle orders for {store}?",
        "माफ़ कीजिए, क्या आप ही {store} के ऑर्डर संभालते हैं?",
        "மன்னிக்கவும், {store} கடையில் ஆர்டர் செய்வது நீங்களா?",
    ),
    "verify_clarify": (
        "Could you tell me who I should speak to about stock orders for {store}?",
        "कृपया बताइए, {store} में स्टॉक के ऑर्डर के लिए किससे बात करूँ?",
        "{store} கடையின் சரக்கு ஆர்டரைப் பற்றி யாரிடம் பேசலாம் என்று சொல்ல முடியுமா?",
    ),
    "permission_again": (
        "Is now a good time, or would you prefer that I call back later?",
        "क्या अभी बात करना ठीक रहेगा, या मैं बाद में कॉल करूँ?",
        "இப்போது பேசலாமா? அல்லது பிறகு அழைக்கலாமா?",
    ),
    "permission_clarify": (
        "Would you like to talk about your stock now?",
        "क्या अभी स्टॉक के बारे में बात कर लें?",
        "சரக்கைப் பற்றி இப்போது பேசலாமா?",
    ),
    "verify_last": (
        "Sorry, the line isn’t very clear. If you handle orders for {store}, please just say yes.",
        "माफ़ कीजिए, आवाज़ साफ़ नहीं आ रही। अगर आप {store} के ऑर्डर देखते हैं, तो बस ‘हाँ’ बोल दीजिए।",
        "மன்னிக்கவும், குரல் தெளிவாக இல்லை. நீங்கள் {store} ஆர்டர்களைப் பார்த்தால், ‘ஆம்’ என்று மட்டும் சொல்லுங்கள்.",
    ),
    "permission_last": (
        "Sorry, the line isn’t very clear. If you can talk now, please just say yes. Otherwise I’ll call back later.",
        "माफ़ कीजिए, आवाज़ साफ़ नहीं आ रही। अगर अभी बात कर सकते हैं तो बस ‘हाँ’ बोल दीजिए, वरना मैं बाद में कॉल कर लूँगा।",
        "மன்னிக்கவும், குரல் தெளிவாக இல்லை. இப்போது பேச முடிந்தால் ‘ஆம்’ என்று சொல்லுங்கள், இல்லையென்றால் பிறகு அழைக்கிறேன்.",
    ),
    "opening_end": (
        "I’ll leave it here for now. Thank you for your time, and have a good day.",
        "ठीक है जी, मैं अभी कॉल यहीं रखता हूँ। आपके समय के लिए धन्यवाद।",
        "சரி, அழைப்பை இத்துடன் முடிக்கிறேன். உங்கள் நேரத்திற்கு நன்றி.",
    ),
    "wrong": (
        "Thank you for letting me know, and sorry for the trouble. I’ll end the call here.",
        "बताने के लिए धन्यवाद, असुविधा के लिए माफ़ी चाहता हूँ। मैं कॉल यहीं समाप्त करता हूँ।",
        "தெரிவித்ததற்கு நன்றி, சிரமத்திற்கு மன்னிக்கவும். இந்த அழைப்பை இத்துடன் முடிக்கிறேன்.",
    ),
    "opt_out": (
        "Understood, I’ve recorded your preference. We won’t make these calls to this number again. Thank you.",
        "जी, आपकी पसंद दर्ज कर ली है। इस नंबर पर आगे ऐसे कॉल नहीं आएँगे। धन्यवाद।",
        "உங்கள் விருப்பத்தைப் பதிவு செய்துவிட்டேன். இந்த எண்ணுக்கு இனி இதுபோன்ற அழைப்புகள் வராது. நன்றி.",
    ),
    "busy": (
        "Of course. What day and time would suit you for a callback?",
        "जी ज़रूर। दोबारा कॉल करने के लिए कौन सा दिन और समय ठीक रहेगा?",
        "நிச்சயமாக. மீண்டும் அழைக்க எந்த நாளும் நேரமும் வசதியாக இருக்கும்?",
    ),
    "busy_retry": (
        "Sorry, I didn’t catch the time. Could you say a day and time between 9 AM and 8 PM, for example ‘tomorrow at 11 AM’?",
        "माफ़ कीजिए, समय ठीक से समझ नहीं पाया। कृपया सुबह 9 से रात 8 बजे के बीच का दिन और समय बताइए, जैसे ‘कल सुबह 11 बजे’।",
        "மன்னிக்கவும், நேரம் புரியவில்லை. காலை 9 முதல் இரவு 8 மணிக்குள் ஒரு நாளும் நேரமும் சொல்லுங்கள், உதாரணமாக ‘நாளை காலை 11 மணிக்கு’.",
    ),
    "callback": (
        "Thank you. I’ve noted a callback for {when} India time. Have a good day.",
        "धन्यवाद जी। {when} भारत के समय पर आपका कॉलबैक दर्ज कर लिया है।",
        "நன்றி. இந்திய நேரப்படி {when} மீண்டும் அழைக்கப் பதிவு செய்துள்ளேன்.",
    ),
    "close": (
        "No problem at all. Thank you for your time, and have a good day.",
        "कोई बात नहीं जी। समय देने के लिए धन्यवाद, आपका दिन शुभ हो।",
        "பரவாயில்லை. உங்கள் நேரத்திற்கு நன்றி.",
    ),
    "human": (
        "Of course. I’ve asked a sales representative to get in touch with you. Thank you for your time.",
        "जी ज़रूर। मैंने सेल्स प्रतिनिधि से आपसे संपर्क करने का अनुरोध दर्ज कर दिया है। धन्यवाद।",
        "நிச்சயமாக. விற்பனைப் பிரதிநிதி உங்களைத் தொடர்புகொள்ளக் கோரிக்கை பதிவு செய்துள்ளேன். நன்றி.",
    ),
    "handover": (
        "I’m sorry we couldn’t complete this today. A sales representative will call you to finish your order. Thank you for your patience.",
        "माफ़ कीजिए, आज ठीक से बात नहीं हो पाई। हमारे सेल्स प्रतिनिधि आपको कॉल करके ऑर्डर पूरा करेंगे। आपके धैर्य के लिए धन्यवाद।",
        "மன்னிக்கவும், இன்று முடிக்க முடியவில்லை. விற்பனைப் பிரதிநிதி உங்களை அழைத்து ஆர்டரை முடிப்பார். நன்றி.",
    ),
    "complaint": (
        "I’m sorry there was a problem with the delivery. I’ve recorded it so a sales representative can follow up with you.",
        "डिलीवरी में दिक्कत के लिए हमें खेद है। मैंने इसे दर्ज कर लिया है, सेल्स प्रतिनिधि आपसे संपर्क करेंगे।",
        "விநியோகத்தில் சிக்கல் ஏற்பட்டதற்கு வருந்துகிறோம். விற்பனைப் பிரதிநிதி கவனிக்கப் புகாரைப் பதிவு செய்துள்ளேன்.",
    ),
    "insight": (
        "Thank you for sharing what you’re seeing in the market. I’ve made a note of it. Have a good day.",
        "बाज़ार की जानकारी देने के लिए धन्यवाद जी। मैंने नोट कर लिया है।",
        "சந்தைத் தகவலை பகிர்ந்ததற்கு நன்றி. அதை பதிவு செய்துள்ளேன்.",
    ),
    "discount": (
        "I don’t have any scheme or discount information on this call. The price I quote is the distributor billing price. Would you like a sales representative to tell you about current schemes?",
        "माफ़ कीजिए, इस कॉल पर मेरे पास किसी स्कीम या छूट की जानकारी नहीं है। मैं जो रेट बताता हूँ, वह डिस्ट्रीब्यूटर का बिलिंग रेट है। क्या सेल्स प्रतिनिधि आपको चल रही स्कीम के बारे में बताएँ?",
        "மன்னிக்கவும், இந்த அழைப்பில் திட்டம் அல்லது தள்ளுபடி தகவல் இல்லை. நான் சொல்லும் விலை விநியோகஸ்தர் விலை. தற்போதைய திட்டங்களைப் பற்றி விற்பனைப் பிரதிநிதி சொல்லட்டுமா?",
    ),
    "language": (
        "Of course, we can continue in English.",
        "जी ज़रूर, हम हिंदी में बात कर सकते हैं।",
        "நிச்சயமாக, தமிழில் தொடரலாம்.",
    ),
    "silence": (
        "Sorry, I couldn’t hear you. Could you please say that again?",
        "माफ़ कीजिए, आपकी आवाज़ नहीं आई। क्या आप दोबारा बोलेंगे?",
        "மன்னிக்கவும், உங்கள் குரல் கேட்கவில்லை. மீண்டும் சொல்ல முடியுமா?",
    ),
    "clarify": (
        "Sorry, I didn’t quite catch that. Could you please tell me the product, pack size and quantity again?",
        "माफ़ कीजिए, ठीक से समझ नहीं पाया। कृपया सामान का नाम, पैक साइज़ और संख्या एक बार फिर बताइए।",
        "மன்னிக்கவும், சரியாகப் புரியவில்லை. பொருள் பெயர், பேக் அளவு, எண்ணிக்கையை மீண்டும் சொல்ல முடியுமா?",
    ),
    "clarify_need": (
        "Sorry, could you say that again? The product name or pack size will help me find it.",
        "माफ़ कीजिए, ठीक से सुन नहीं पाया। आप किस सामान की बात कर रहे थे?",
        "மன்னிக்கவும், மீண்டும் சொல்ல முடியுமா? பொருளின் பெயர் அல்லது பேக் அளவைச் சொன்னால் பார்த்துச் சொல்கிறேன்.",
    ),
    "hold_order": (
        "Of course, I’ve paused the order. Please tell me what you’d like to change, or let me know if you’d like to cancel it.",
        "जी, मैंने ऑर्डर रोक दिया है। कृपया बताइए क्या बदलना है, या क्या पूरा ऑर्डर रद्द कर दूँ?",
        "ஆர்டரைத் தற்காலிகமாக நிறுத்தியுள்ளேன். என்ன மாற்ற வேண்டும் அல்லது ரத்து செய்ய வேண்டுமா என்று சொல்லுங்கள்.",
    ),
    "conditional_order": (
        "I’ve paused the order because I can’t confirm that condition on this call. Would you like a sales representative to follow up?",
        "मैंने ऑर्डर रोक दिया है, क्योंकि इस शर्त की पुष्टि मैं इस कॉल पर नहीं कर सकता। क्या सेल्स प्रतिनिधि आपसे बात करें?",
        "அந்த நிபந்தனையை இங்கே உறுதி செய்ய முடியாததால் ஆர்டரை நிறுத்தியுள்ளேன். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "condition_hold": (
        "The order is still on hold. I can ask a representative to check the condition. To go ahead without it, please say ‘continue without that condition’.",
        "ऑर्डर अभी रुका हुआ है। प्रतिनिधि से शर्त की जाँच करा सकते हैं। बिना शर्त आगे बढ़ने के लिए कृपया कहें ‘उस शर्त के बिना आगे बढ़ें’।",
        "ஆர்டர் இன்னும் நிறுத்தப்பட்டுள்ளது. பிரதிநிதி நிபந்தனையைச் சரிபார்க்கலாம். நிபந்தனை இல்லாமல் தொடர ‘அந்த நிபந்தனை இல்லாமல் தொடருங்கள்’ என்று சொல்லுங்கள்.",
    ),
    "repeat_request": (
        "Understood. Please tell me the product, pack and quantity you’d like to order now.",
        "ठीक है जी। अब कृपया सामान, पैक साइज़ और संख्या फिर से बताइए।",
        "சரி. இப்போது வேண்டிய பொருள், பேக் அளவு, எண்ணிக்கையை மீண்டும் சொல்லுங்கள்.",
    ),
    "shelf_stock": (
        "Understood, thank you. Would you like to top up anything today? If so, how many would you like?",
        "समझ गया जी। क्या आज कुछ स्टॉक भरना है? अगर हाँ, तो कितने पैक भेज दूँ?",
        "புரிந்தது. இன்று கூடுதல் சரக்கு வேண்டுமா? வேண்டுமென்றால் எத்தனை பேக் வேண்டும்?",
    ),
    "budget_ask": (
        "Sure. What’s the maximum total in rupees you’d like to keep this order within?",
        "जी ज़रूर। इस ऑर्डर का ज़्यादा से ज़्यादा बजट कितने रुपये रखूँ?",
        "இந்த ஆர்டரின் அதிகபட்ச பட்ஜெட் எத்தனை ரூபாய்?",
    ),
    "budget_set": (
        "Of course, I’ll keep the order within {budget} rupees.",
        "जी, मैं ऑर्डर {budget} रुपये के अंदर रखूँगा।",
        "ஆர்டரை {budget} ரூபாய்க்குள் வைத்துக்கொள்கிறேன்.",
    ),
    "budget_exceeded": (
        "That would bring the order to {total} rupees, which is above your {budget} rupee limit. Which item or quantity would you like to change?",
        "इससे ऑर्डर {total} रुपये का हो जाएगा, जो आपके {budget} रुपये के बजट से ज़्यादा है। कृपया बताइए, कौन सा सामान या संख्या बदलें?",
        "இந்த ஆர்டர் {total} ரூபாய். உங்கள் {budget} ரூபாய் வரம்பை மீறுகிறது. எந்தப் பொருளை அல்லது எண்ணிக்கையை மாற்ற விரும்புகிறீர்கள்?",
    ),
    "product_information": (
        "For ingredients, allergens or expiry, please check the current pack label. I don’t have those details here. Would you like a sales representative to follow up?",
        "सामग्री, एलर्जी या एक्सपायरी की जानकारी के लिए कृपया पैक का लेबल देखें, यह जानकारी मेरे पास नहीं है। क्या सेल्स प्रतिनिधि आपसे बात करें?",
        "பொருட்கள், ஒவ்வாமை அல்லது காலாவதி விவரங்களுக்கு தற்போதைய பேக் லேபிளைப் பாருங்கள். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "service_question": (
        "A sales representative can check delivery, order status or credit for you. Would you like them to follow up?",
        "डिलीवरी, ऑर्डर की स्थिति या उधार की जानकारी सेल्स प्रतिनिधि दे सकते हैं। क्या वे आपसे संपर्क करें?",
        "விநியோகம், ஆர்டர் நிலை அல்லது கடன் குறித்து விற்பனைப் பிரதிநிதி சரிபார்க்கலாம். அவர் தொடர்புகொள்ளட்டுமா?",
    ),
    "margin_question": (
        "I can share the distributor billing price and the printed MRP. Your margin depends on your selling price and costs. Would you like a sales representative to help compare packs or terms?",
        "मैं बिलिंग रेट और छपा हुआ MRP बता सकता हूँ। मार्जिन आपकी बिक्री कीमत और लागत पर निर्भर करता है। क्या तुलना के लिए सेल्स प्रतिनिधि आपसे बात करें?",
        "விநியோகஸ்தர் விலையையும் அச்சிடப்பட்ட MRP-யையும் சொல்ல முடியும். லாபம் உங்கள் விற்பனை விலையையும் செலவையும் பொறுத்தது. ஒப்பிட பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "message_question": (
        "I can share prices on this call. Would you like a sales representative to follow up about messages?",
        "मैं इस कॉल पर कीमत बता सकता हूँ। मैसेज के बारे में क्या सेल्स प्रतिनिधि आपसे संपर्क करें?",
        "இந்த அழைப்பில் விலைகளைச் சொல்ல முடியும். செய்தி அனுப்பும் விருப்பம் குறித்து விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "repeat_named_product": (
        "I can look up what you ordered last time for a single product. Which product and pack would you like to repeat?",
        "मैं किसी एक सामान की पिछली संख्या देख सकता हूँ। कृपया बताइए, कौन सा सामान और पैक दोबारा चाहिए?",
        "ஒரு பொருளின் முந்தைய எண்ணிக்கையைப் பார்க்க முடியும். எந்தப் பொருள், பேக் மீண்டும் வேண்டும்?",
    ),
    "split_order": (
        "Sorry, I couldn’t follow all of those items, so I haven’t changed your order yet. Could you give me one product, pack and quantity at a time?",
        "माफ़ कीजिए, सभी सामान ठीक से समझ नहीं पाया, इसलिए ऑर्डर में अभी बदलाव नहीं किया। कृपया एक-एक करके सामान, पैक और संख्या बताइए।",
        "மன்னிக்கவும், சில பொருட்கள் தெளிவாக இல்லை. ஆர்டரை மாற்றவில்லை. ஒவ்வொரு பொருளின் பெயர், பேக் அளவு, எண்ணிக்கையைத் தனித்தனியாகச் சொல்லுங்கள்.",
    ),
    "unknown": (
        "Sorry, I didn’t quite follow. I can help with products, prices, stock and your order. Would you like a sales representative to call you instead?",
        "माफ़ कीजिए, मैं ठीक से समझ नहीं पाया। मैं सामान, रेट, स्टॉक और ऑर्डर में मदद कर सकता हूँ। क्या आप चाहेंगे कि सेल्स प्रतिनिधि आपसे बात करें?",
        "மன்னிக்கவும், புரியவில்லை. பேக், விலை, இருப்பு, ஆர்டர் ஆகியவற்றில் உதவ முடியும். விற்பனைப் பிரதிநிதி தொடர்புகொள்ளட்டுமா?",
    ),
    "count_only": (
        "Sorry, I want to get this right. How many {product} should I add? Please say just the number, for example 25.",
        "माफ़ कीजिए, सही लिखना चाहता हूँ। {product} के कितने पीस जोड़ूँ? कृपया सिर्फ़ संख्या बोलिए, जैसे पच्चीस।",
        "மன்னிக்கவும், {product} எத்தனை சேர்க்கட்டும்? எண்ணிக்கையை மட்டும் சொல்லுங்கள், உதாரணமாக 25.",
    ),
    "stuck": (
        "I’m sorry, I’m having trouble following. Could you say it in one short sentence, such as ‘Parachute 500 ml, 10 pieces’?",
        "माफ़ कीजिए, मुझे समझने में दिक्कत हो रही है। कृपया एक छोटे वाक्य में बोलिए, जैसे ‘Parachute 500 ml के 10 पीस’।",
        "மன்னிக்கவும், புரிந்துகொள்ள சிரமமாக உள்ளது. ‘Parachute 500 ml, 10 பீஸ்’ போல ஒரு சிறிய வாக்கியத்தில் சொல்லுங்கள்.",
    ),
    "choose": (
        "Which pack would you like? We have {options}.",
        "इसमें {options} मिलते हैं। आपको कौन सा पैक चाहिए?",
        "எந்தப் பேக் வேண்டும்? {options} ஆகியவை உள்ளன.",
    ),
    "which_line": (
        "Sorry, which item should I make {quantity}: {options}?",
        "माफ़ कीजिए, {quantity} पीस किस सामान के लिए रखूँ: {options}?",
        "மன்னிக்கவும், {quantity} எந்தப் பொருளுக்கு: {options}?",
    ),
    "pack_missing": (
        "Sorry, {product} doesn’t come in {size}. It comes in {options}. Which one would you like?",
        "माफ़ कीजिए, {product} {size} में नहीं आता। यह {options} में आता है। आपको कौन सा चाहिए?",
        "மன்னிக்கவும், {product} {size} அளவில் வராது. {options} அளவுகளில் வரும். எது வேண்டும்?",
    ),
    "pack_missing_one": (
        "Sorry, {product} doesn’t come in {size}. It only comes in {option}. Shall I put down {quantity} {unit} of the {option} pack?",
        "माफ़ कीजिए, {product} {size} में नहीं आता, सिर्फ़ {option} में आता है। क्या {option} के {quantity} {unit} लिख दूँ?",
        "மன்னிக்கவும், {product} {size} அளவில் வராது, {option} மட்டுமே. {option} {quantity} {unit} குறிக்கட்டுமா?",
    ),
    "pack_missing_pick": (
        "Sorry, {product} doesn’t come in {size}. It only comes in {option}. Would you like that pack?",
        "माफ़ कीजिए, {product} {size} में नहीं आता, सिर्फ़ {option} में आता है। क्या वही लें?",
        "மன்னிக்கவும், {product} {size} அளவில் வராது, {option} மட்டுமே. அதையே எடுக்கலாமா?",
    ),
    "pack_clarify": (
        "Just so I get the right one, which pack would you like: {options}?",
        "जी, सही पैक लिखने के लिए बताइए, इनमें से कौन सा चाहिए: {options}?",
        "சரியான பேக்கைக் குறிக்க, இதில் எது வேண்டும்: {options}?",
    ),
    "pack_retry": (
        "Sorry, you can just say the pack, for example {example}.",
        "माफ़ कीजिए, सिर्फ़ पैक का नाम बता दीजिए, जैसे {example}।",
        "மன்னிக்கவும், பேக்கின் பெயர் மட்டும் சொல்லலாம். உதாரணமாக {example}.",
    ),
    "paired_intro": (
        "Sure, I’ve noted both regular Parachute and Parachute Advansed. Let’s pick the packs one at a time. {question}",
        "जी, रेगुलर Parachute और Parachute Advansed, दोनों नोट कर लिए हैं। एक-एक करके पैक तय कर लेते हैं। {question}",
        "சரி, ரெகுலர் Parachute மற்றும் Parachute Advansed இரண்டையும் குறித்துக்கொண்டேன். ஒவ்வொன்றாகப் பேக்கைத் தேர்வு செய்யலாம். {question}",
    ),
    "paired_choice": (
        "Of course. Would you like both regular Parachute and Advansed, or just one of them?",
        "जी, क्या आपको रेगुलर Parachute और Advansed दोनों चाहिए, या इनमें से एक?",
        "ரெகுலர் Parachute, Advansed இரண்டுமே வேண்டுமா? அல்லது ஒன்று போதுமா?",
    ),
    "each_quantity": (
        "Got it, {quantity} pieces of each.",
        "ठीक है जी, दोनों के {quantity}-{quantity} पीस।",
        "சரி. ஒவ்வொன்றும் {quantity} பீஸ்.",
    ),
    "line_added": (
        "Thank you, I’ve added {quantity} of {product} to your order.",
        "जी, {product} के {quantity} पीस ऑर्डर में जोड़ दिए हैं।",
        "{product} {quantity} பீஸ் ஆர்டரில் சேர்த்துவிட்டேன்.",
    ),
    "lines_added": (
        "I’ve added {items}.",
        "जी, {items} ऑर्डर में जोड़ दिए हैं।",
        "{items} ஆர்டரில் சேர்த்துவிட்டேன்.",
    ),
    "line_kept": (
        "Yes, I have {quantity} of {product} in your order.",
        "जी, {product} के {quantity} पीस ऑर्डर में लिख लिए हैं।",
        "ஆம், {product} {quantity} உங்கள் ஆர்டரில் உள்ளது.",
    ),
    "quantity": (
        "How many {product} would you like?",
        "जी, {product} के कितने पैक भेज दूँ?",
        "{product} எத்தனை பேக் வேண்டும்?",
    ),
    "quantity_clarify": (
        "Sorry, how many {product} should I put down?",
        "माफ़ कीजिए, {product} के कुल कितने पीस लिख दूँ?",
        "மன்னிக்கவும், {product} மொத்தம் எத்தனை பீஸ் குறிக்கட்டும்?",
    ),
    "quantity_conflict": (
        "I heard {counts} for {product}. Which number should I keep?",
        "{product} के लिए मुझे {counts} सुनाई दिया। कृपया बताइए, कितने पीस रखूँ?",
        "{product} க்கு {counts} என்று கேட்டது. எந்த எண்ணிக்கையை வைக்கலாம்?",
    ),
    "box": (
        "Could you tell me the total number of pieces? I don’t have a confirmed box size for this item.",
        "कृपया कुल कितने पीस चाहिए, यह बता दीजिए। इस सामान के एक बॉक्स में कितने पीस आते हैं, इसकी पक्की जानकारी मेरे पास नहीं है।",
        "மொத்தம் எத்தனை தனிப் பேக்குகள் வேண்டும்? ஒரு பெட்டியில் எத்தனை பேக் என்று உறுதியான தகவல் இல்லை.",
    ),
    "too_many": (
        "I’m sorry, your distributor has only {available} {unit} of {product} right now. Shall I put down {available}, or would you like a smaller number?",
        "माफ़ कीजिए, डिस्ट्रीब्यूटर के पास अभी {product} के सिर्फ़ {available} {unit} हैं। क्या {available} लिख दूँ, या कोई कम संख्या बताएँगे?",
        "மன்னிக்கவும், உங்கள் விநியோகஸ்தரிடம் {product} {available} {unit} மட்டுமே உள்ளது. {available} குறிக்கட்டுமா, அல்லது குறைவான எண்ணிக்கை வேண்டுமா?",
    ),
    "stock_changed": (
        "I’m sorry, the stock changed while we were talking, so I’ve removed these items. Currently available: {items}.",
        "माफ़ कीजिए, बात करते समय स्टॉक बदल गया, इसलिए ये सामान हटाने पड़े। अभी उपलब्ध हैं: {items}।",
        "மன்னிக்கவும், பேசிக்கொண்டிருந்தபோது இருப்பு மாறியதால் சில பொருட்களை நீக்கினேன். தற்போதைய இருப்பு {items}.",
    ),
    "out": (
        "I’m sorry, {product} is out of stock with your distributor right now.",
        "माफ़ कीजिए, अभी आपके डिस्ट्रीब्यूटर के पास {product} स्टॉक में नहीं है।",
        "மன்னிக்கவும், உங்கள் விநியோகஸ்தரிடம் தற்போது {product} இருப்பு இல்லை.",
    ),
    "alternative": (
        "Would {product} at {price} rupees each work for you instead?",
        "क्या इसकी जगह {product}, {price} रुपये प्रति पैक, आपके काम आएगा?",
        "{product} ஒரு பேக் {price} ரூபாய். அது உங்களுக்கு சரியாக இருக்குமா?",
    ),
    "no_larger": (
        "I’m sorry, your distributor doesn’t have a larger pack of this in stock. Shall we continue with the current pack?",
        "माफ़ कीजिए, डिस्ट्रीब्यूटर के पास इसका बड़ा पैक अभी नहीं है। क्या इसी पैक के साथ आगे बढ़ें?",
        "இந்தப் பொருளின் பெரிய பேக் இருப்பில் இல்லை. தற்போதைய பேக் போதுமா?",
    ),
    "price": (
        "{product} is {price} rupees each at the distributor billing price, and the printed MRP is {mrp} rupees. Your distributor has {available} in stock. Would you like to add some to your order?",
        "{product} का डिस्ट्रीब्यूटर बिलिंग रेट {price} रुपये प्रति पीस है, और छपा हुआ MRP {mrp} रुपये है। अभी {available} पीस उपलब्ध हैं। क्या इसे ऑर्डर में जोड़ दूँ?",
        "{product} விநியோகஸ்தர் விலை ஒரு பேக்குக்கு {price} ரூபாய். அச்சிடப்பட்ட MRP {mrp} ரூபாய். {available} பேக் இருப்பில் உள்ளது. ஆர்டரில் சேர்க்கட்டுமா?",
    ),
    "price_options": (
        "Here are the billing prices: {items}. Which pack would you like?",
        "जी, बिलिंग रेट इस तरह हैं: {items}। आपको कौन सा पैक चाहिए?",
        "விநியோகஸ்தர் விலைகள்: {items}. எந்தப் பேக் வேண்டும்?",
    ),
    "price_item": (
        "{product}, {price} rupees",
        "{product} {price} रुपये",
        "{product} {price} ரூபாய்",
    ),
    "catalogue": (
        "Yes, {product} is available. Your distributor has {available} {unit} in stock. How many would you like?",
        "जी, {product} उपलब्ध है। डिस्ट्रीब्यूटर के पास अभी {available} {unit} हैं। आपको कितने चाहिए?",
        "ஆம், {product} இருப்பில் உள்ளது. உங்கள் விநியோகஸ்தரிடம் {available} {unit} உள்ளது. எத்தனை வேண்டும்?",
    ),
    "availability_options": (
        "Your distributor currently has {items}. Which pack would you like?",
        "जी, डिस्ट्रीब्यूटर के पास अभी {items} हैं। आपको कौन सा पैक चाहिए?",
        "ஆம், உங்கள் விநியோகஸ்தரிடம் {items} உள்ளது. எந்தப் பேக் வேண்டும்?",
    ),
    "availability_item": (
        "{available} of {product}",
        "{product} के {available} {unit}",
        "{product} {available} {unit}",
    ),
    "availability_out": (
        "no {product} right now",
        "{product} स्टॉक में नहीं है",
        "{product} இருப்பில் இல்லை",
    ),
    "product_info": (
        "{name} is a Marico {category} product. {details}.",
        "{name} Marico का {category} का प्रोडक्ट है। {details}।",
        "{name} Marico நிறுவனத்தின் {category} பொருள். {details}.",
    ),
    "browse_items": (
        "Of course. Your distributor has items such as {items}. Which one would you like to know about?",
        "जी ज़रूर, डिस्ट्रीब्यूटर के पास {items} जैसे सामान उपलब्ध हैं। किसके बारे में बताऊँ?",
        "உங்கள் விநியோகஸ்தரிடம் {items} போன்ற பொருட்கள் உள்ளன. எதைப் பற்றி சொல்லலாம்?",
    ),
    "browse_range": (
        "Of course. In {range}, your distributor has {items}. Which one shall I check for you?",
        "जी ज़रूर, {range} में डिस्ट्रीब्यूटर के पास {items} उपलब्ध हैं। इनमें से किसका पैक देखूँ?",
        "{range} வகையில் உங்கள் விநியோகஸ்தரிடம் {items} உள்ளன. எதைப் பார்க்கலாம்?",
    ),
    "range_line": (
        "{range}: {items}",
        "{range} में {items}",
        "{range}: {items}",
    ),
    "browse_overview": (
        "Of course. Your distributor stocks these ranges. {ranges}. Which range or product shall I go through?",
        "जी ज़रूर, डिस्ट्रीब्यूटर के पास ये सामान हैं। {ranges}। किस श्रेणी या सामान के बारे में बताऊँ?",
        "உங்கள் விநியோகஸ்தரிடம் இந்த வகைகள் உள்ளன. {ranges}. எந்த வகையைப் பார்க்கலாம்?",
    ),
    "demand": (
        "Among shops supplied by your distributor, the biggest monthly sellers that are in stock are {items}. Shall I check one of these for you?",
        "आपके डिस्ट्रीब्यूटर से माल लेने वाली दुकानों में हर महीने सबसे ज़्यादा {items} बिकते हैं, और ये स्टॉक में हैं। क्या इनमें से कोई देखूँ?",
        "உங்கள் விநியோகஸ்தரிடம் வாங்கும் கடைகளில் மாதந்தோறும் அதிகம் விற்பவை {items}. இவை இருப்பில் உள்ளன. ஏதாவது பார்க்கலாமா?",
    ),
    "demand_range": (
        "In {range}, the biggest monthly sellers among shops supplied by your distributor are {items}. Shall I check one of these for you?",
        "{range} में आपके डिस्ट्रीब्यूटर की दुकानों पर हर महीने सबसे ज़्यादा {items} बिकते हैं। क्या इनमें से कोई देखूँ?",
        "{range} வகையில் மாதந்தோறும் அதிகம் விற்பவை {items}. ஏதாவது பார்க்கலாமா?",
    ),
    "browse_empty": (
        "I’m sorry, I couldn’t find anything in stock for that. Is there another product I can check for you?",
        "माफ़ कीजिए, उस तरह का सामान अभी स्टॉक में नहीं मिला। क्या कोई दूसरा सामान देखूँ?",
        "அந்த வகையில் இப்போது இருப்பு கிடைக்கவில்லை. வேறு பொருள் பார்க்கலாமா?",
    ),
    "browse_no_more": (
        "You’ve already chosen the products I found in that range. Shall I check another category for you?",
        "इस श्रेणी के उपलब्ध सामान आपके ऑर्डर में पहले से हैं। क्या कोई दूसरी श्रेणी देखूँ?",
        "அந்த வகையில் கிடைத்த பொருட்கள் உங்கள் ஆர்டரில் உள்ளன. வேறு வகையைப் பார்க்கலாமா?",
    ),
    "stock_coverage": (
        "I’m sorry, I can only check Marico products here. Your distributor can tell you about other brands. Is there a Marico product I can check for you?",
        "माफ़ कीजिए, मैं यहाँ सिर्फ़ Marico का स्टॉक देख सकता हूँ। दूसरी कंपनियों के बारे में आपके डिस्ट्रीब्यूटर बता पाएँगे। क्या Marico का कोई सामान देखूँ?",
        "மன்னிக்கவும், இங்கே Marico இருப்பை மட்டுமே பார்க்க முடியும். மற்ற நிறுவனங்களைப் பற்றி உங்கள் விநியோகஸ்தர் சொல்வார். Marico பொருள் ஏதாவது பார்க்கலாமா?",
    ),
    "repeat_question": (
        "I’m sorry, I missed your question. Could you ask it once more?",
        "माफ़ कीजिए, आपका सवाल मुझसे छूट गया। कृपया एक बार फिर पूछिए।",
        "மன்னிக்கவும், உங்கள் கேள்வியைத் தவறவிட்டேன். மீண்டும் கேட்க முடியுமா?",
    ),
    "who_am_i": (
        "I’m Marico’s automated order assistant. I’m calling to help you reorder from your distributor’s stock.",
        "जी, मैं Marico का ऑटोमेटेड ऑर्डर सहायक हूँ। आपके डिस्ट्रीब्यूटर के स्टॉक से ऑर्डर लेने में आपकी मदद के लिए कॉल किया है।",
        "நான் Marico நிறுவனத்தின் தானியங்கி ஆர்டர் உதவியாளர். உங்கள் விநியோகஸ்தரின் இருப்பிலிருந்து ஆர்டர் செய்ய உதவ அழைத்தேன்.",
    ),
    "running_total": (
        "So far your order comes to {total} rupees.",
        "अभी तक आपके ऑर्डर का कुल {total} रुपये है।",
        "இதுவரை உங்கள் ஆர்டர் மொத்தம் {total} ரூபாய்.",
    ),
    "draft_listing": (
        "Yes, your order has {items}.",
        "जी, आपके ऑर्डर में {items} हैं।",
        "ஆம், உங்கள் ஆர்டரில் {items} உள்ளது.",
    ),
    "draft_missing": (
        "Not yet, that item isn’t in your order. Would you like me to add it?",
        "जी, वह सामान अभी ऑर्डर में नहीं जुड़ा है। क्या उसे जोड़ दूँ?",
        "அந்தப் பொருள் இன்னும் ஆர்டரில் சேரவில்லை. சேர்க்கட்டுமா?",
    ),
    "draft_missing_short": (
        "That item isn’t in your order yet.",
        "वह सामान अभी ऑर्डर में नहीं जुड़ा है।",
        "அந்தப் பொருள் இன்னும் ஆர்டரில் சேரவில்லை.",
    ),
    "add_question": (
        "Would you like me to add {product} to your order?",
        "क्या {product} आपके ऑर्डर में जोड़ दूँ?",
        "{product} உங்கள் ஆர்டரில் சேர்க்கட்டுமா?",
    ),
    "add_any": (
        "Would you like to order one of these packs?",
        "क्या इनमें से कोई पैक ऑर्डर में जोड़ दूँ?",
        "இவற்றில் ஏதாவது பேக்கை ஆர்டரில் சேர்க்கட்டுமா?",
    ),
    "pack_price": (
        "the {pack} pack is {price} rupees",
        "{pack} का पैक {price} रुपये का है",
        "{pack} பேக் {price} ரூபாய்",
    ),
    "not_in_stock": (
        "but it is out of stock right now",
        "पर अभी स्टॉक में नहीं है",
        "ஆனால் இப்போது இருப்பில் இல்லை",
    ),
    "anything_else": (
        "Would you like anything else, or shall I read your order back?",
        "क्या कुछ और चाहिए, या मैं आपका ऑर्डर पढ़कर सुना दूँ?",
        "வேறு ஏதாவது வேண்டுமா, அல்லது உங்கள் ஆர்டரைப் படித்துக் காட்டட்டுமா?",
    ),
    "skip_line": (
        "No problem, I won’t add {product}.",
        "ठीक है जी, {product} नहीं जोड़ रहा।",
        "சரி, {product} சேர்க்கவில்லை.",
    ),
    "skip_offer": (
        "No problem, I’ll leave that out.",
        "जी, कोई बात नहीं, उसे छोड़ देते हैं।",
        "சரி, அதைத் தவிர்த்துவிடலாம்.",
    ),
    "prior": (
        "Last time you took {last} {unit} of {product}. Would {quantity} work for you this time?",
        "पिछली बार आपने {product} के {last} {unit} लिए थे। क्या इस बार भी {quantity} भेज दूँ?",
        "கடந்த முறை {product} {last} வாங்கினீர்கள். இப்போது {quantity} போதுமா?",
    ),
    "prior_limited": (
        "Last time you took {last} {unit} of {product}. Your distributor has {quantity} right now. Would {quantity} work for you?",
        "पिछली बार आपने {product} के {last} {unit} लिए थे। अभी डिस्ट्रीब्यूटर के पास {quantity} ही हैं। क्या {quantity} भेज दूँ?",
        "கடந்த முறை {product} {last} வாங்கினீர்கள். இப்போது {quantity} மட்டுமே இருப்பில் உள்ளது. {quantity} போதுமா?",
    ),
    "no_recommendation": (
        "I can look up any product for you. Which product or pack are you looking for?",
        "मैं आपके लिए कोई भी सामान देख सकता हूँ। बताइए, कौन सा सामान या पैक चाहिए?",
        "நீங்கள் கேட்கும் பொருளைப் பார்க்க முடியும். எந்தப் பேக் தேவை?",
    ),
    "trial": (
        "Would you also like to try {quantity} of {product} at {price} rupees each?",
        "क्या आप ट्रायल के लिए {product} के {quantity} पैक भी लेना चाहेंगे? इसका बिलिंग रेट {price} रुपये प्रति पैक है।",
        "{product} {quantity} பேக் முயற்சி செய்ய விரும்புகிறீர்களா? ஒரு பேக் {price} ரூபாய்.",
    ),
    "line": (
        "{quantity} {unit} of {product}",
        "{product} के {quantity} {unit}",
        "{product} {quantity} {unit}",
    ),
    "readback": (
        "Let me read your order back. {lines}. The total at distributor billing price is {total} rupees. Should I place the order?",
        "एक बार आपका ऑर्डर पढ़ देता हूँ। {lines}। डिस्ट्रीब्यूटर के बिलिंग रेट पर कुल {total} रुपये हैं। क्या मैं ऑर्डर लगा दूँ?",
        "உங்கள் ஆர்டர். {lines}. விநியோகஸ்தர் விலையில் மொத்தம் {total} ரூபாய். ஆர்டர் செய்யலாமா?",
    ),
    "confirm_ask": (
        "Sorry, could you say that again? Shall I place the order I just read out? Please say yes or no.",
        "माफ़ कीजिए, बस पक्का कर लूँ, क्या अभी बताया हुआ ऑर्डर लगा दूँ? कृपया हाँ या नहीं बोलिए।",
        "மன்னிக்கவும், இப்போது படித்த ஆர்டரை செய்யலாமா? ஆம் அல்லது இல்லை என்று சொல்லுங்கள்.",
    ),
    "empty": (
        "Your order is empty right now. What would you like to order?",
        "अभी आपके ऑर्डर में कोई सामान नहीं है। आप क्या मँगवाना चाहेंगे?",
        "ஆர்டர் பட்டியல் காலியாக உள்ளது. என்ன வாங்க விரும்புகிறீர்கள்?",
    ),
    "confirmed": (
        "Thank you! Your order for {total} rupees has been confirmed. Have a good day.",
        "धन्यवाद जी! आपका {total} रुपये का ऑर्डर दर्ज हो गया है। आपका दिन शुभ हो।",
        "நன்றி! {total} ரூபாய்க்கான உங்கள் ஆர்டர் பதிவு செய்யப்பட்டுள்ளது.",
    ),
}

UNIT_NAMES = {
    "piece": ("pieces", "पीस", "பீஸ்"),
    "sachet": ("sachets", "सैशे", "சாசே"),
}
CATEGORY_NAMES = {
    "coconut oil": ("coconut oil", "नारियल तेल", "தேங்காய் எண்ணெய்"),
    "edible oil": ("edible oil", "खाने के तेल", "சமையல் எண்ணெய்"),
    "foods": ("foods", "खाद्य", "உணவு"),
    "personal care": ("personal care", "पर्सनल केयर", "தனிநபர் பராமரிப்பு"),
}
RANGE_NAMES = {
    "coconut_oil": ("coconut oil", "नारियल तेल", "தேங்காய் எண்ணெய்"),
    "edible_oil": ("cooking oil", "खाने के तेल", "சமையல் எண்ணெய்"),
    "oil": ("oils", "तेल", "எண்ணெய்"),
    "foods": ("foods", "खाने के सामान", "உணவு"),
    "personal_care": ("personal care", "पर्सनल केयर", "தனிநபர் பராமரிப்பு"),
    "hair_care": ("hair care", "बालों की देखभाल", "முடி பராமரிப்பு"),
}
OR_WORDS = {"en-IN": " or ", "hi-IN": " या ", "ta-IN": " அல்லது "}
AND_WORDS = {"en-IN": " and ", "hi-IN": " और ", "ta-IN": " மற்றும் "}


def join_all(locale, phrases):
    phrases = list(phrases)
    if len(phrases) < 2:
        return "".join(phrases)
    return ", ".join(phrases[:-1]) + AND_WORDS[locale] + phrases[-1]
INDEX = {"en-IN": 0, "hi-IN": 1, "ta-IN": 2}
PACK_LABELS = {
    "hi-IN": {"ml": "मिलीलीटर", "litre": "लीटर", "g": "ग्राम", "kg": "किलो"},
    "ta-IN": {"ml": "மில்லி லிட்டர்", "litre": "லிட்டர்", "g": "கிராம்", "kg": "கிலோ"},
}


def say(locale, key, **fields):
    return MESSAGES[key][INDEX[locale]].format(**fields)


def spoken_pack(locale, product):
    size, unit = product.pack.split()
    return f"{size} {PACK_LABELS.get(locale, {}).get(unit, unit)}"


def spoken_product(locale, product, *, with_pack=True):
    if not with_pack:
        return product.name
    return f"{product.name} {spoken_pack(locale, product)}"


def spoken_unit(locale, product):
    return UNIT_NAMES.get(product.unit, ("packs", "पैक", "பேக்"))[INDEX[locale]]


def range_name(locale, key):
    return RANGE_NAMES[key][INDEX[locale]]


def spoken_category(locale, product):
    names = CATEGORY_NAMES.get(product.category.casefold())
    return names[INDEX[locale]] if names else product.category


def choice_list(locale, products):
    """Name packs compactly: 'Saffola Gold 1 litre or 5 litre' instead of repeating the product name."""
    groups = {}
    for product in products:
        groups.setdefault(product.name, []).append(spoken_pack(locale, product))
    if len(groups) == 1:
        (name, packs), = groups.items()
        return f"{name} {packs[0]}" if len(packs) == 1 else f"{name} {', '.join(packs[:-1])}{OR_WORDS[locale]}{packs[-1]}"
    phrases = [f"{name} {', '.join(packs)}" for name, packs in groups.items()]
    if len(phrases) == 2:
        return OR_WORDS[locale].join(phrases)
    return "; ".join(phrases[:-1]) + ";" + OR_WORDS[locale] + phrases[-1]


def pretty_invoice(catalogue, basket, locale):
    phrases = [
        say(locale, "line", quantity=qty, unit=spoken_unit(locale, catalogue.products[sku]),
            product=spoken_product(locale, catalogue.products[sku]))
        for sku, qty in basket.items()
    ]
    total = sum(catalogue.products[sku].price * qty for sku, qty in basket.items())
    return say(locale, "readback", lines=join_all(locale, phrases), total=rupees(total))
