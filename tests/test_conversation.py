"""Conversation quality: questions get answers, context survives, and nothing loops or discards an order."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from marico import create_app

from test_campaign import CallHarness


class ConversationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lifetime = TemporaryDirectory()
        cls.addClassCleanup(lifetime.cleanup)
        cls.temp = Path(lifetime.name)

    def setUp(self):
        self.app = create_app(database=self.temp / (self._testMethodName + ".sqlite3"))
        self.client = self.app.test_client()

    def call(self, rid="R003", at="15:30", **other):
        return CallHarness(self.client, rid, at, **other)

    def test_questions_during_a_pack_choice_are_answered_not_looped(self):
        call = self.call()
        choice = call.say("Saffola Gold available है?")
        self.assertIn("13", choice)
        self.assertIn("5 लीटर", choice)
        who = call.say("आप कौन बोल रहे हो?")
        self.assertIn("ऑर्डर सहायक", who)
        self.assertIn("Saffola Gold", who)
        self.assertNotEqual(call.say("मेरा order क्या है अभी तक?"), choice)
        call.say("1 लीटर वाला 5 दे दो")
        self.assertEqual(call.basket, {"P006": 5})

    def test_two_misunderstandings_drop_the_pending_question(self):
        call = self.call()
        prompt = call.say("Parachute चाहिए")
        self.assertIn("कौन सा पैक", prompt)
        call.say("blah blah")
        reply = call.say("something random")
        self.assertNotIn("कौन सा पैक", reply)
        self.assertIn("प्रतिनिधि", reply)
        self.assertEqual(call.call["status"], "connected")

    def test_total_and_basket_questions_keep_the_open_offer(self):
        call = self.call()
        offer = call.say("Parachute 500 ml के 12 piece भेज दो")
        self.assertIn("Livon", offer)
        total = call.say("total कितना हुआ?")
        self.assertIn("2112", total)
        self.assertIn("Livon", total)
        self.assertIn("12", call.say("मेरे order में क्या है?"))
        call.say("हाँ")
        self.assertEqual(call.basket, {"P001": 12, "P013": 2})

    def test_product_question_keeps_trial_and_bare_quantity_goes_to_the_offer(self):
        call = self.call()
        call.say("Parachute 500 ml के 12 piece भेज दो")
        info = call.say("Livon क्या है?")
        self.assertIn("पर्सनल केयर", info)
        self.assertIn("84", info)
        self.assertIn("ट्रायल", info)
        call.say("ठीक है 3 दे दो")
        self.assertEqual(call.basket, {"P001": 12, "P013": 3})

    def test_natural_hindi_confirmation_places_the_order(self):
        call = self.call()
        call.say("Parachute 500 ml के 10 भेज दो")
        call.say("नहीं रहने दो")
        self.assertIsNotNone(call.call["readback"])
        self.assertEqual(call.acknowledge().status_code, 200)
        self.assertIn("1760", call.say("हाँ order लगा दो"))
        self.assertEqual(call.call["order"]["order_value_inr"], 1760)

    def test_soft_ok_is_not_an_order_confirmation(self):
        call = self.call("R064", "10:30", locale="en-IN")
        call.say("Send 10 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge()
        call.say("ok")
        self.assertIsNone(call.call["order"])

    def test_go_ahead_after_heard_readback_places_the_order(self):
        call = self.call("R064", "10:30", locale="en-IN")
        call.say("Send 10 Parachute 500 ml")
        call.say("No thanks")
        call.acknowledge()
        call.say("Yes, go ahead")
        self.assertEqual(call.call["order"]["order_value_inr"], 1760)

    def test_no_mid_order_never_discards_the_basket(self):
        call = self.call("R064", "10:30", locale="en-IN")
        self.assertIn("26", call.say("Please send 50 Parachute 500 ml"))
        call.say("नहीं")
        self.assertEqual(call.call["status"], "connected")
        self.assertEqual(call.basket, {})
        call.say("Send 10 Nihar 200 ml")
        call.say("No thanks")
        self.assertIsNotNone(call.call["readback"])
        hold = call.say("no")
        self.assertTrue("paused" in hold or "रोक" in hold, hold)
        self.assertEqual(call.call["status"], "connected")
        self.assertEqual(call.basket, {"P017": 10})

    def test_yes_to_stock_limit_takes_the_available_units(self):
        call = self.call("R064", "10:30", locale="en-IN")
        call.say("Please send 50 Parachute 500 ml")
        call.say("Yes")
        self.assertEqual(call.basket, {"P001": 26})

    def test_stock_question_is_not_a_price_question(self):
        call = self.call("R064", "10:30", locale="en-IN")
        reply = call.say("How much stock of Nihar 500 ml?")
        self.assertIn("43", reply)
        self.assertNotIn("MRP", reply)
        jasmine = self.call().say("Jasmine का stock कितना है?")
        self.assertIn("129", jasmine)
        self.assertNotIn("MRP", jasmine)

    def test_price_question_for_a_family_lists_each_pack(self):
        call = self.call()
        reply = call.say("Nihar का rate बताओ")
        self.assertIn("76", reply)
        self.assertIn("148", reply)

    def test_browsing_oils_and_other_companies(self):
        call = self.call("R064", "10:30", locale="en-IN")
        oils = call.say("Which oils do you have?")
        self.assertIn("Saffola Gold", oils)
        self.assertNotIn("Oats", oils)
        self.assertIn("Marico", call.say("Do you have oils from other companies?"))
        self.assertIn("oils", call.say("I need some oil"))

    def test_repeated_count_for_one_pack_is_not_a_conflict(self):
        call = self.call()
        call.say("Set Wet gel भी 5 डाल दो")
        self.assertEqual(call.basket, {"P014": 5})
        call.say("Jasmine 200 ml के 50 piece और Jasmine 200 ml के भी 50 piece")
        self.assertEqual(call.basket["P004"], 50)

    def test_removing_something_not_in_the_order(self):
        call = self.call()
        call.say("Parachute 500 ml 20 कर दो")
        reply = call.say("Set Wet हटा दो")
        self.assertIn("नहीं जुड़ा", reply)
        self.assertEqual(call.basket, {"P001": 20})

    def test_thats_all_closes_an_unfinished_catalogue_question(self):
        call = self.call()
        call.say("Parachute 500 ml के 10 भेज दो")
        call.say("नहीं रहने दो")
        call.say("Nihar का भी rate बताओ")
        readback = call.say("ठीक है बस इतना")
        self.assertIn("1760", readback)
        self.assertIsNotNone(call.call["readback"])

    def test_opening_accepts_natural_identity_and_answers_who_is_calling(self):
        call = self.call(shop=False)
        self.assertIn("ऑर्डर सहायक", call.say("आप कौन बोल रहे हो?"))
        self.assertEqual(call.call["phase"], "verify")
        call.say("हाँ जी, मैं ही देखता हूँ")
        self.assertEqual(call.call["phase"], "permission")
        call.say("हाँ बोलिए")
        self.assertEqual(call.call["phase"], "shop")

    def test_silence_keeps_the_open_question(self):
        call = self.call()
        call.say("Parachute चाहिए")
        self.assertIn("आवाज़ नहीं आई", call.say("।"))
        call.say("500 ml के 10")
        self.assertEqual(call.basket, {"P001": 10})

    def test_romanised_hindi_questions(self):
        call = self.call()
        self.assertIn("176", call.say("Parachute 500 ml ka bhaav kya chal raha hai?"))
        call.say("12 de do")
        self.assertIn("2112", call.say("Kitne ka maal ban gaya sab milake?"))
        self.assertIn("Set Wet", call.say("Woh Set Wet wala kaisa product hai?"))
        self.assertEqual(call.basket, {"P001": 12})
        call.say("Haan theek hai, kal baat karte hain")
        self.assertEqual(call.call["status"], "connected")
        call.say("kal 11 baje")
        self.assertEqual(call.call["outcome"], "callback_queued")

    def test_open_ended_and_category_browsing(self):
        call = self.call()
        overview = call.say("kya kya samaan available hai?")
        for expected in ("नारियल तेल", "खाने के तेल", "खाने के सामान", "पर्सनल केयर", "Livon Serum", "Saffola Oats"):
            self.assertIn(expected, overview)
        foods = call.say("foods mein kya kya hai?")
        self.assertIn("Peanut Butter", foods)
        self.assertNotIn("Coconut Oil", foods)
        care = call.say("personal care ke kaun se products hain?")
        self.assertIn("Set Wet Deodorant", care)
        self.assertNotIn("Saffola", care)
        hair = call.say("hair care mein kya milega?")
        self.assertIn("Livon Serum", hair)
        self.assertNotIn("Deodorant", hair)
        oils = call.say("तेल में कौन कौन से products हैं?")
        self.assertIn("Nihar", oils)
        self.assertNotIn("Oats", oils)
        self.assertEqual(call.basket, {})

    def test_demand_question_uses_distributor_purchase_history(self):
        call = self.call("R064", "10:30", locale="en-IN")
        demand = call.say("What products are in demand?")
        self.assertIn("Saffola Gold 5 litre", demand)
        self.assertIn("distributor", demand)
        self.assertIn("136", call.say("Parachute 1 litre"))
        call.say("Send 4")
        self.assertEqual(call.basket, {"P003": 4})
        hindi = self.call()
        self.assertIn("तेल में", hindi.say("oil mein kya zyada bikta hai?"))
        self.assertIn("बिकते हैं", hindi.say("आजकल क्या ज़्यादा बिक रहा है?"))

    def test_offer_and_scheme_questions_are_answered_honestly(self):
        call = self.call()
        for question in ("kisi product par discount hai kya?", "कोई scheme चल रही है क्या?"):
            reply = call.say(question)
            self.assertIn("स्कीम", reply)
            self.assertIn("प्रतिनिधि", reply)
        english = self.call("R064", "10:30", locale="en-IN")
        self.assertIn("scheme", english.say("Any offers going on?"))
        self.assertEqual(english.call["tasks"], [])
        self.assertEqual(english.call["status"], "connected")

    def test_taking_the_offer_accepts_the_add_on(self):
        call = self.call("R064", "10:30", locale="en-IN")
        call.say("Send 10 Parachute 500 ml")
        call.say("I'll take the offer")
        self.assertEqual(call.basket, {"P001": 10, "P006": 9})

    def test_reported_set_wet_call_takes_the_count_first_time(self):
        call = self.call(shop=False)
        for text in ("जी हाँ, मैं Marico provision का order देखता हूँ।", "खाइए।"):
            call.say(text)
        self.assertEqual(call.call["phase"], "shop")
        self.assertIn("115", call.say("Friends Provisions, set wet deodorant कितना available हुआ आपके पास?"))
        offer = call.say("25 piece कर दो आप।")
        self.assertEqual(call.basket, {"P015": 25})
        self.assertIn("Livon", offer)
        repeat = call.say("25 pieces कर दो बोला तो। 25, 25.")
        self.assertIn("25 पीस", repeat)
        self.assertEqual(call.basket, {"P015": 25})
        call.say("नहीं नहीं, मैंने क्या बोला? 25 piece pack कर दो, तो कर दो।")
        self.assertEqual(call.basket, {"P015": 25})
        call.say("25 piece set weight order करने हैं मेरे को।")
        self.assertEqual(call.basket, {"P015": 25})

    def test_natural_answers_to_how_many(self):
        accepted = ("25 piece कर दो आप", "अरे 25 बोला ना", "भाई 25 लिख लो", "पच्चीस", "pachis kar do", "just 25",
                    "25 pieces I said", "chalo 25 kar do", "25 se kaam chal jayega", "deo ke 25", "मुझे 25 चाहिए")
        rejected = ("25 Maggi bhi", "25 mat bhejo", "पिछली बार 25 लिए थे", "मेरे पास 25 पड़े हैं", "25 ya 30")
        for index, answer in enumerate(accepted + rejected):
            with self.subTest(answer=answer):
                call = CallHarness(create_app(database=self.temp / f"count-{index}.sqlite3").test_client(), "R003")
                call.say("Set Wet deodorant kitna available hai?")
                call.say(answer)
                self.assertEqual(call.basket, {"P015": 25} if answer in accepted else {})

    def test_repeated_confusion_ends_in_a_handover_not_a_loop(self):
        call = self.call()
        call.say("Set Wet deodorant kitna available hai?")
        replies = [call.say(text) for text in ("uske Maggi 25 wale", "uske Maggi 25 wale", "hmm kuch bhi", "blah blah")]
        self.assertEqual(len(set(replies)), len(replies))
        self.assertIn("प्रतिनिधि", call.say("pata nahi"))
        self.assertEqual(call.call["outcome"], "escalated")
        self.assertEqual(call.call["tasks"][0]["kind"], "human")

    def heard_readback(self, tag="main", rid="R003"):
        app = create_app(database=self.temp / f"{self._testMethodName}-{tag}.sqlite3")
        call = CallHarness(app.test_client(), rid)
        call.say("Parachute 500 ml के 10 भेज दो")
        call.say("नहीं रहने दो")
        self.assertIsNotNone(call.call["readback"])
        self.assertEqual(call.acknowledge().status_code, 200)
        return call

    def test_ji_after_a_heard_readback_places_the_order(self):
        call = self.heard_readback()
        call.say("जी।")
        self.assertEqual(call.call["order"]["order_value_inr"], 1760)

    def test_confirmation_inside_a_longer_sentence(self):
        for index, sentence in enumerate(("मैंने कुछ सामान नहीं बोला, मैंने कहा जी order लगा दीजिए।",
                                          "मैंने order लगाने को ही बोला ना?")):
            with self.subTest(sentence=sentence):
                call = self.heard_readback(str(index))
                call.say(sentence)
                self.assertIsNotNone(call.call["order"])

    def test_negated_or_conditional_placement_never_confirms(self):
        for index, sentence in enumerate(("order अभी मत लगाओ", "ruko, order baad mein laga dena",
                                          "agar kal tak aaye to order laga do")):
            with self.subTest(sentence=sentence):
                call = self.heard_readback(str(index))
                call.say(sentence)
                self.assertIsNone(call.call["order"])

    def test_unclear_reply_after_readback_gets_a_short_yes_no_question(self):
        call = self.heard_readback()
        reply = call.say("हम्म।")
        self.assertIn("हाँ या नहीं", reply)
        self.assertNotIn("Parachute", reply)
        call.say("हाँ")
        self.assertEqual(call.call["order"]["order_value_inr"], 1760)

    def test_three_items_in_one_sentence_keep_every_line(self):
        call = self.call()
        stock = call.say("200 ml Parachute Advance Aloe Vera 50 piece और Parachute Advance Jasmine भी 50 piece "
                         "और Parachute Coconut Oil 25 piece.")
        self.assertIn("38", stock)
        pack = call.say("38 लिख दो।")
        self.assertEqual(call.basket, {"P005": 38, "P004": 50})
        self.assertIn("Parachute Coconut Oil 500 मिलीलीटर, 200 मिलीलीटर या 1 लीटर", pack)
        call.say("200 ml")
        self.assertEqual(call.basket, {"P005": 38, "P004": 50, "P002": 25})

    def test_comma_separated_items(self):
        call = self.call()
        call.say("Parachute Advance Aloe, Parachute Advance Aloe Vera 30 piece, Parachute Advance Jasmine 50 piece, "
                 "Parachute Coconut Oil 200 ml 25 piece.")
        self.assertEqual(call.basket, {"P005": 30, "P004": 50, "P002": 25})

    def test_self_correction_keeps_the_instructed_number(self):
        call = self.call()
        call.say("Parachute 500 ml के 10 भेज दो")
        call.say("2 से कुछ नहीं होगा, 10 piece कर दो।")
        self.assertEqual(call.basket, {"P001": 10, "P013": 10})
        call.say("Parachute coconut oil 25 piece कर दो, 10 कम बोल दिया मैंने।")
        self.assertEqual(call.basket, {"P001": 25, "P013": 10})
        listed = self.call("R087").say("Parachute 500 ml I want 50 pieces, 15 pieces, 15")
        self.assertIn("50, 15", listed)

    def test_say_it_is_a_misheard_go_ahead(self):
        call = self.call(shop=False)
        call.say("Ji haan.")
        call.say("Say it.")
        self.assertEqual(call.call["phase"], "shop")

    def test_size_without_brand_inherits_the_product_named_before_it(self):
        call = self.call()
        call.say("मुझे Parachute oil की 200 ml की bottles चाहिए 50, 500 ml की bottles चाहिए 10.")
        self.assertEqual(call.basket, {"P002": 50, "P001": 10})

    def test_pack_that_does_not_exist_names_the_real_packs_and_keeps_the_count(self):
        call = self.call()
        reply = call.say("Saffola Gold 500 ml 20 piece")
        self.assertIn("500 मिलीलीटर में नहीं आता", reply)
        self.assertIn("1 लीटर या 5 लीटर", reply)
        self.assertIn("नहीं आता", call.say("500 ml 10 piece pack कर दो।"))
        call.say("1 लीटर")
        self.assertEqual(call.basket, {"P006": 10})  # the latest count given wins
        only = call.say("Sabola Active 5 ml 15 piece.")
        self.assertIn("सिर्फ़ 1 लीटर", only)
        self.assertIn("15", only)
        self.assertIn("सिर्फ़ 6", call.say("हाँ"))  # D001 holds only six Saffola Active 1 litre
        call.say("हाँ")
        self.assertEqual(call.basket, {"P006": 10, "P008": 6})

    def test_question_inside_an_order_is_answered(self):
        call = self.call()
        reply = call.say("Parachute Advance Aloe Vera Oil 15 piece चाहिए, 200 ml की bottles. Parachute Advance. "
                         "जो दूसरा वाला कौन सा parachute advance होगा आपके पास?")
        self.assertEqual(call.basket, {"P005": 15})
        self.assertIn("Jasmine", reply)
        self.assertIn("129", reply)
        self.assertIn("छूट गया", call.say("नहीं, मैंने आपसे कुछ पूछा था अभी just."))

    def test_family_question_lists_every_pack_even_after_ordering_one(self):
        call = self.call()
        call.say("Parachute Advance Aloe Vera 200 ml 15 piece")
        call.say("नहीं रहने दो")
        reply = call.say("Marico Advance कौनसे-कौनसे available होंगे आपके पास?")
        self.assertIn("Jasmine", reply)
        self.assertIn("Aloe Vera", reply)
        advance = call.say("इसके अलावा कोई और Marico का Advance Oil available है आपके पास?")
        self.assertIn("Jasmine", advance)
        self.assertNotIn("Saffola", advance)

    def test_product_names_do_not_switch_the_reply_language(self):
        call = self.call()
        self.assertIn("नहीं आता", call.say("Sabola Active 5 ml 15 piece."))
        self.assertEqual(call.call["locale"], "hi-IN")

    def test_retailer_transcript_with_two_parachute_variants(self):
        # Replays the reported Friends Provisions call end to end.
        call = self.call(shop=False)
        for text in ("Ji haan.", "Bolie.", "।",
                     "Parachute Advanced और Parachute का stock कम है तो मुझे restock करवाना है।",
                     "Parachute Advanced Coconut Oil or Parachute Normal Coconut Oil.",
                     "Parachute Advance Jasmine 200 milliliter, also the regular Parachute coconut oil.",
                     "50 pieces कर दो उसके और normal Parachute coconut oil के भी 50 pieces कर दो।",
                     "200 ml के 50 piece."):
            call.say(text)
        self.assertEqual(call.basket, {"P004": 50, "P002": 50})
        answer = call.say("रहने दो नहीं। Also. Advance Coconut Oil जो Jasmine वाला था वो भी तो बोला था मैंने अपना add किया है क्या?")
        self.assertIn("Jasmine", answer)
        self.assertNotIn("Livon", answer)
        self.assertIn("Saffola Gold", call.say("और क्या-क्या items हैं आपके पास available?"))
        self.assertIn("Marico", call.say("इसके अलावा और क्या-क्या दूसरे companies के oil available हैं distributor के पास?"))
        self.assertEqual(call.basket, {"P004": 50, "P002": 50})
        self.assertIn("9000", call.say("बस इतना"))
        call.acknowledge()
        call.say("हाँ जी लगा दीजिए")
        self.assertEqual(call.call["order"]["order_value_inr"], 9000)


if __name__ == "__main__":
    unittest.main()
