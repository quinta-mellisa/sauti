"""Labelled eval requests. Each case: (text, intent, entities). Module comes from the intent catalog.

Sets: EN (English), SW (Kiswahili), MIXED (code-mixed + Sheng), SPOKEN (transcribed speech with fillers).
The expected input language is the set's `lang` ("spoken" cases carry their own language in SPOKEN_LANG).
"""
EN = [
    ("Draft payment reminders for overdue invoices", "draft_reminders", {}),
    ("Show me customers who have not paid", "unpaid_customers", {}),
    ("Which customers have unpaid invoices?", "unpaid_customers", {}),
    ("List all customers with outstanding invoices", "unpaid_customers", {}),
    ("Who owes us money?", "unpaid_customers", {}),
    ("Show overdue invoices", "overdue_invoices", {}),
    ("Which invoices are more than 30 days overdue?", "overdue_invoices", {"days": 30}),
    ("Overdue invoices for Twiga Distributors", "overdue_invoices", {"customer": "Twiga Distributors"}),
    ("What is the balance for Mama Mboga Supplies?", "customer_balance", {"customer": "Mama Mboga Supplies"}),
    ("How much does Nairobi Office Mart owe?", "customer_balance", {"customer": "Nairobi Office Mart"}),
    ("Payments received this month", "payments_received", {}),
    ("Show payments received from Twiga", "payments_received", {"customer": "Twiga"}),
    ("Give me the receivables report", "receivables_report", {}),
    ("Who has paid and who hasn't, and how much is owed?", "receivables_report", {}),
    ("Show the aging summary", "aging_summary", {}),
    ("Aged receivables please", "aging_summary", {}),
    ("What do we owe our vendors?", "vendor_balances", {}),
    ("Show vendor balances", "vendor_balances", {}),
    ("How much stock of 70061 do we have?", "item_stock", {"item": "70061"}),
    ("Check stock for 70063", "item_stock", {"item": "70063"}),
    ("Which items are low on stock?", "low_stock", {}),
    ("Show items below reorder point", "low_stock", {}),
    ("Show details for vendor V00010", "vendor_details", {"vendor": "V00010"}),
    ("List open purchase orders", "open_purchase_orders", {}),
    ("What is the status of purchase order 106001?", "purchase_order_status", {"po_number": "106001"}),
    ("Create a purchase requisition for 20 of 70062", "create_requisition", {"item": "70062", "quantity": 20}),
    ("Show the employee directory", "employee_directory", {}),
    ("Show my profile", "my_profile", {}),
    ("How many leave days do I have left?", "my_leave_balance", {}),
    ("What is my annual leave balance?", "my_leave_balance", {"leave_type": "ANNUAL"}),
    ("Show my leave requests", "my_leave_requests", {}),
    ("Which leave requests are waiting for my approval?", "pending_leave_approvals", {}),
    ("Apply for annual leave from 2027-01-10 to 2027-01-14", "apply_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-10", "date_to": "2027-01-14"}),
    ("Answer in English", "set_reply_language", {"language": "EN"}),
    ("Reply in Swahili from now on", "set_reply_language", {"language": "SW"}),
    ("Hi, good morning", "greeting", {}),
]
SW = [
    ("Andaa vikumbusho vya malipo kwa ankara zilizochelewa", "draft_reminders", {}),
    ("Nionyeshe wateja ambao hawajalipa", "unpaid_customers", {}),
    ("Ni wateja gani wana ankara ambazo hazijalipwa?", "unpaid_customers", {}),
    ("Orodhesha wateja wote wenye deni", "unpaid_customers", {}),
    ("Nani anatudai pesa?", "unpaid_customers", {}),
    ("Nionyeshe ankara zilizochelewa kulipwa", "overdue_invoices", {}),
    ("Ankara zipi zimechelewa zaidi ya siku 30?", "overdue_invoices", {"days": 30}),
    ("Ankara zilizochelewa za Twiga Distributors", "overdue_invoices", {"customer": "Twiga Distributors"}),
    ("Salio la Mama Mboga Supplies ni kiasi gani?", "customer_balance", {"customer": "Mama Mboga Supplies"}),
    ("Nairobi Office Mart wanatudai kiasi gani?", "customer_balance", {"customer": "Nairobi Office Mart"}),
    ("Nionyeshe malipo yaliyopokelewa mwezi huu", "payments_received", {}),
    ("Malipo tuliyopokea kutoka kwa Twiga", "payments_received", {"customer": "Twiga"}),
    ("Nipe ripoti ya madeni ya wateja", "receivables_report", {}),
    ("Nani amelipa na nani hajalipa, na kila mmoja anadaiwa kiasi gani?", "receivables_report", {}),
    ("Nionyeshe muhtasari wa umri wa madeni", "aging_summary", {}),
    ("Muhtasari wa madeni kwa umri tafadhali", "aging_summary", {}),
    ("Tunadaiwa na wasambazaji kiasi gani?", "vendor_balances", {}),
    ("Nionyeshe salio la wasambazaji", "vendor_balances", {}),
    ("Tuna bidhaa ngapi za 70061 stoo?", "item_stock", {"item": "70061"}),
    ("Angalia hifadhi ya 70063", "item_stock", {"item": "70063"}),
    ("Ni bidhaa zipi zimepungua stoo?", "low_stock", {}),
    ("Nionyeshe bidhaa zilizo chini ya kiwango cha kuagiza upya", "low_stock", {}),
    ("Nionyeshe maelezo ya msambazaji V00010", "vendor_details", {"vendor": "V00010"}),
    ("Orodhesha maagizo ya ununuzi yaliyo wazi", "open_purchase_orders", {}),
    ("Hali ya agizo la ununuzi 106001 ikoje?", "purchase_order_status", {"po_number": "106001"}),
    ("Tengeneza ombi la ununuzi la 70062 vipande 20", "create_requisition", {"item": "70062", "quantity": 20}),
    ("Nionyeshe orodha ya wafanyakazi", "employee_directory", {}),
    ("Nionyeshe wasifu wangu", "my_profile", {}),
    ("Nimebakiwa na siku ngapi za likizo?", "my_leave_balance", {}),
    ("Salio langu la likizo ya mwaka ni lipi?", "my_leave_balance", {"leave_type": "ANNUAL"}),
    ("Nionyeshe maombi yangu ya likizo", "my_leave_requests", {}),
    ("Maombi gani ya likizo yanasubiri idhini yangu?", "pending_leave_approvals", {}),
    ("Naomba likizo ya mwaka kuanzia 2027-01-10 hadi 2027-01-14", "apply_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-10", "date_to": "2027-01-14"}),
    ("Nijibu kwa Kiswahili", "set_reply_language", {"language": "SW"}),
    ("Jibu kwa Kiingereza kuanzia sasa", "set_reply_language", {"language": "EN"}),
]
MIXED = [
    ("Andaa payment reminders za invoices zilizochelewa", "draft_reminders", {}),
    ("Nionyeshe customers ambao hawajalipa invoices", "unpaid_customers", {}),
    ("Wateja wangapi wana unpaid invoices?", "unpaid_customers", {}),
    ("Wanatudai doh ngapi kwa jumla?", "unpaid_customers", {}),
    ("Nani hajatuma pesa bado?", "unpaid_customers", {}),
    ("Show overdue invoices za wateja wote", "overdue_invoices", {}),
    ("Invoices zimechelewa zaidi ya siku 60", "overdue_invoices", {"days": 60}),
    ("Overdue za Twiga Distributors ni ngapi?", "overdue_invoices", {"customer": "Twiga Distributors"}),
    ("Balance ya Mama Mboga Supplies ni ngapi?", "customer_balance", {"customer": "Mama Mboga Supplies"}),
    ("Nairobi Office Mart wanatudai pesa ngapi?", "customer_balance", {"customer": "Nairobi Office Mart"}),
    ("Payments tulizopokea this month", "payments_received", {}),
    ("Twiga wamelipa lini last time? Show payments zao", "payments_received", {"customer": "Twiga"}),
    ("Nipe receivables report ya wateja", "receivables_report", {}),
    ("Nani amelipa, nani hajalipa, na amount ya kila mmoja", "receivables_report", {}),
    ("Aging summary ya madeni tafadhali", "aging_summary", {}),
    ("Nionyeshe aging ya customers", "aging_summary", {}),
    ("Tunadaiwa na vendors pesa ngapi?", "vendor_balances", {}),
    ("Vendor balances zote tafadhali", "vendor_balances", {}),
    ("Stoo ya 70061 imebaki ngapi?", "item_stock", {"item": "70061"}),
    ("Check stock ya 70063 kwa stoo", "item_stock", {"item": "70063"}),
    ("Ni items gani zimeisha stoo?", "low_stock", {}),
    ("Low stock items zipi?", "low_stock", {}),
    ("Nipe details za vendor V00010", "vendor_details", {"vendor": "V00010"}),
    ("LPO zilizo open ni zipi?", "open_purchase_orders", {}),
    ("LPO 106001 iko status gani?", "purchase_order_status", {"po_number": "106001"}),
    ("Tengeneza requisition ya 70062 quantity 20", "create_requisition", {"item": "70062", "quantity": 20}),
    ("Show employee directory ya kampuni", "employee_directory", {}),
    ("Nionyeshe my profile", "my_profile", {}),
    ("Leave balance yangu ni ngapi?", "my_leave_balance", {}),
    ("Nimebaki na siku ngapi za annual leave?", "my_leave_balance", {"leave_type": "ANNUAL"}),
    ("Show leave requests zangu", "my_leave_requests", {}),
    ("Leave requests zipi zinasubiri approval yangu?", "pending_leave_approvals", {}),
    ("Nataka likizo, annual leave 2027-01-10 to 2027-01-14", "apply_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-10", "date_to": "2027-01-14"}),
    ("Nijibu in English tafadhali", "set_reply_language", {"language": "EN"}),
    ("Reply kwa Kiswahili tu", "set_reply_language", {"language": "SW"}),
]
SPOKEN = [
    ("eeh andaa... umm vikumbusho vya malipo kwa wateja", "draft_reminders", {}),
    ("eeh... nionyeshe... umm... invoices za Twiga", "overdue_invoices", {"customer": "Twiga"}),
    ("sasa basi eeh wateja ambao hawajalipa", "unpaid_customers", {}),
    ("uhh show me um customers who haven't paid", "unpaid_customers", {}),
    ("eeh nani... nani anatudai pesa", "unpaid_customers", {}),
    ("umm overdue invoices please", "overdue_invoices", {}),
    ("eeh ankara... ankara zilizochelewa zaidi ya siku thelathini", "overdue_invoices", {"days": 30}),
    ("basi eeh salio la Mama Mboga", "customer_balance", {"customer": "Mama Mboga"}),
    ("uh what's the balance for um Nairobi Office Mart", "customer_balance", {"customer": "Nairobi Office Mart"}),
    ("eeh malipo... umm malipo ya mwezi huu", "payments_received", {}),
    ("um payments from Twiga uh this month", "payments_received", {"customer": "Twiga"}),
    ("sasa eeh nipe ripoti ya madeni", "receivables_report", {}),
    ("uh receivables report um please", "receivables_report", {}),
    ("eeh aging... aging summary", "aging_summary", {}),
    ("umm tunadaiwa na wasambazaji... kiasi gani", "vendor_balances", {}),
    ("uh vendor balances um all of them", "vendor_balances", {}),
    ("eeh stoo ya... umm 70061 imebaki ngapi", "item_stock", {"item": "70061"}),
    ("um how much stock uh 70064", "item_stock", {"item": "70064"}),
    ("eeh bidhaa... bidhaa zipi zimepungua", "low_stock", {}),
    ("uhh low stock um items", "low_stock", {}),
    ("umm msambazaji V00020 eeh maelezo yake", "vendor_details", {"vendor": "V00020"}),
    ("eeh LPO... LPO zilizo wazi", "open_purchase_orders", {}),
    ("um status of uh purchase order 106001", "purchase_order_status", {"po_number": "106001"}),
    ("eeh tengeneza ombi la ununuzi... 70062 ishirini", "create_requisition", {"item": "70062", "quantity": 20}),
    ("uh um employee directory", "employee_directory", {}),
    ("eeh wasifu wangu", "my_profile", {}),
    ("umm nina siku ngapi za likizo... eeh zilizobaki", "my_leave_balance", {}),
    ("uh how many leave days um do I have", "my_leave_balance", {}),
    ("eeh maombi yangu ya likizo", "my_leave_requests", {}),
    ("um which leave requests uh need my approval", "pending_leave_approvals", {}),
    ("eeh naomba likizo ya mwaka... 2027-01-10 hadi 2027-01-14", "apply_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-10", "date_to": "2027-01-14"}),
    ("umm nijibu kwa Kiswahili", "set_reply_language", {"language": "SW"}),
    ("uh answer in English um please", "set_reply_language", {"language": "EN"}),
]
# Expected input language per set (spoken: guessed per case by script, see SPOKEN_LANG below).
LANG = {"EN": "en", "SW": "sw", "MIXED": "mixed"}
EN.append(("Retrieve customer C00060: name, city and email", "customer_details", {"customer": "C00060"}))
SW.extend([("Habari, mambo vipi?", "greeting", {}),
           ("Nipe maelezo ya mteja C00060", "customer_details", {"customer": "C00060"})])
MIXED.extend([("Hi, habari ya asubuhi", "greeting", {}),
              ("Nionyeshe customer details za C00060", "customer_details", {"customer": "C00060"})])
SPOKEN.extend([("eeh habari yako", "greeting", {}),
               ("umm nipe details za customer C00060", "customer_details", {"customer": "C00060"})])

SETS = {"EN": EN, "SW": SW, "MIXED": MIXED, "SPOKEN": SPOKEN}


def spoken_lang(text: str) -> str:
    """Spoken cases mix fillers (eeh/umm) with real content: label by the content words."""
    sw_markers = ("eeh", "basi", "sasa", "nionyeshe", "wateja", "ankara", "malipo", "stoo", "bidhaa", "likizo", "nijibu",
                  "msambazaji", "wasambazaji", "salio", "nipe", "naomba", "nina", "tunadaiwa", "tengeneza", "maombi", "wasifu")
    en_markers = ("um", "uh", "uhh", "show", "please", "balance", "payments", "invoices", "status", "employee", "low stock", "answer")
    t = text.lower()
    has_sw = any(m in t.split() or m in t for m in sw_markers if m != "eeh")
    has_en = any(m in t.split() for m in en_markers if m not in ("um", "uh", "uhh"))
    if has_sw and has_en:
        return "mixed"
    return "sw" if has_sw else "en"


def all_cases():
    """Yield dicts: set, text, module, intent, entities, lang."""
    from apps.nlu.catalog import CATALOG

    for name, cases in SETS.items():
        for text, intent, entities in cases:
            lang = spoken_lang(text) if name == "SPOKEN" else LANG[name]
            yield {"set": name, "text": text, "module": CATALOG[intent][0], "intent": intent,
                   "entities": entities, "lang": lang}
