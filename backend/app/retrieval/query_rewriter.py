"""Conversation-aware query rewriting, 125+ drug alias resolution, and OpenFDA 12-section multilingual intent expansion."""

import re
import unicodedata
from typing import Dict, List, Tuple


def strip_accents(text: str) -> str:
    """Remove Latin diacritics (é -> e, è -> e, ê -> e, à -> a, ç -> c) while preserving Arabic script."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def normalize_for_match(text: str) -> str:
    """Lowercase and strip accents for robust cross-lingual pharmaceutical matching."""
    return strip_accents((text or "").lower()).strip()


# Comprehensive dictionary of 125+ US OpenFDA, European, French, and Arabic/Moroccan medications
KNOWN_DRUG_ALIASES: Dict[str, List[str]] = {
    # Analgesics, Antipyretics, NSAIDs, Muscle Relaxants & Migraine
    "paracetamol": [
        "acetaminophen", "paracetamol", "paracétamol", "tylenol", "doliprane", "dafalgan",
        "efferalgan", "panadol", "باراسيتامول", "أسيتامينوفين", "دوليبران", "إيفيرالغان", "دافالغان",
    ],
    "ibuprofen": [
        "ibuprofen", "ibuprofène", "advil", "motrin", "nurofen", "brufen", "antarène", "antarene",
        "spifen", "إيبوبروفين", "أدفيل", "نوروفين",
    ],
    "diclofenac": [
        "diclofenac", "diclofénac", "voltaren", "voltarene", "voltarène", "cataflam", "flector",
        "ديكلوفيناك", "فولتارين",
    ],
    "ketoprofen": [
        "ketoprofen", "kétoprofène", "profenid", "profénid", "bi-profenid", "ketum",
        "كيتوبروفين", "بروفينيد",
    ],
    "naproxen": [
        "naproxen", "naproxène", "aleve", "naprosyn", "anaprox", "apronax", "antadys", "نابروكسين", "أبروناكس",
    ],
    "meloxicam": [
        "meloxicam", "méloxicam", "mobic", "ميلوكسيكام",
    ],
    "celecoxib": [
        "celecoxib", "célécoxib", "celebrex", "سيليكوكسيب", "سيليبريكس",
    ],
    "indomethacin": [
        "indomethacin", "indométacine", "indocin", "إندوميتاسين",
    ],
    "ketorolac": [
        "ketorolac", "toradol", "كيتورولاك",
    ],
    "aspirin": [
        "aspirin", "aspirine", "acetylsalicylic acid", "acide acétylsalicylique",
        "acide acetylsalicylique", "ecotrin", "bayer aspirin", "kardegic", "kardégic", "aspegic", "aspégic",
        "أسبرين", "كاردجيك", "أسبجيك",
    ],
    "phloroglucinol": [
        "phloroglucinol", "spasfon", "سباسفون", "فلوروغلوسينول",
    ],
    "tramadol": [
        "tramadol", "ultram", "topalgic", "contramal", "zamudol", "ixprim", "zaldiar", "ترامادول",
    ],
    "nefopam": [
        "nefopam", "néfopam", "acupan",
    ],
    "pristinamycin": [
        "pristinamycine", "pristinamycin", "pyostacine",
    ],
    "cefpodoxime": [
        "cefpodoxime", "orelox",
    ],
    "fosfomycin": [
        "fosfomycine", "fosfomycin", "monuril", "monurol",
    ],
    "alginate_sodium": [
        "gaviscon", "alginate de sodium", "bicarbonate de sodium",
    ],
    "diosmectite": [
        "diosmectite", "smecta",
    ],
    "domperidone": [
        "dompéridone", "domperidone", "motilium",
    ],
    "racecadotril": [
        "racécadotril", "racecadotril", "tiorfan",
    ],
    "gliclazide": [
        "gliclazide", "diamicron",
    ],
    "acenocoumarol": [
        "acénocoumarol", "acenocoumarol", "sintrom",
    ],
    "fluticasone_salmeterol": [
        "sérétide", "seretide", "salmétérol", "salmeterol",
    ],
    "betamethasone": [
        "bétaméthasone", "betamethasone", "célestène", "celestene",
    ],
    "desloratadine": [
        "desloratadine", "aerius",
    ],
    "bromazepam": [
        "bromazépam", "bromazepam", "lexomil",
    ],
    "cyclobenzaprine": [
        "cyclobenzaprine", "flexeril", "amrix", "سيكلوبنزابرين",
    ],
    "baclofen": [
        "baclofen", "baclofène", "lioresal", "باكلوفين",
    ],
    "methocarbamol": [
        "methocarbamol", "robaxin", "ميثوكاربامول",
    ],
    "sumatriptan": [
        "sumatriptan", "imitrex", "imigrane", "سوماتريبتان",
    ],
    "codeine": [
        "codeine", "codéine", "codoliprane", "klipal", "كودايين",
    ],
    # Antibiotics, Antivirals & Antifungals
    "amoxicillin_clavulanate": [
        "augmentin", "amoxicillin clavulanate", "amoxicillin and clavulanate",
        "amoxicilline acide clavulanique", "amoxicilline / acide clavulanique",
        "co-amoxiclav", "clavulanate", "clavulanique", "ciblor", "أوغمنتين", "اوغمنتين", "كلافولانيك",
    ],
    "amoxicillin": [
        "amoxicillin", "amoxicilline", "amoxil", "clamoxyl", "trimox", "hiconcil",
        "أموبيسيلين", "أموكسيسيلين", "كلاموكسيل",
    ],
    "cephalexin": [
        "cephalexin", "céfalexine", "keflex", "سيفاليكسين",
    ],
    "azithromycin": [
        "azithromycin", "azithromycine", "zithromax", "z-pak", "azix", "zmax",
        "أزيثروميسين", "زيثروماكس",
    ],
    "clarithromycin": [
        "clarithromycin", "clarithromycine", "biaxin", "zeclar", "كلاريثروميسين",
    ],
    "clindamycin": [
        "clindamycin", "clindamycine", "cleocin", "dalacine", "كليندامايسين",
    ],
    "ciprofloxacin": [
        "ciprofloxacin", "ciprofloxacine", "cipro", "ciproxine", "ciflox",
        "سيبروفلوكساسين", "سيبروكسين",
    ],
    "levofloxacin": [
        "levofloxacin", "lévofloxacine", "levaquin", "tavanic", "ليفوفلوكساسين", "تافانيك",
    ],
    "metronidazole": [
        "metronidazole", "métronidazole", "flagyl", "ميترونيدازول", "فلاجيل",
    ],
    "nitrofurantoin": [
        "nitrofurantoin", "nitrofurantoïne", "macrobid", "macrodantin", "furadantine", "نيتروفورانتوين",
    ],
    "doxycycline": [
        "doxycycline", "vibramycin", "vibramycine", "doryx", "tolexine", "دوكسيسيكلين",
    ],
    "cefuroxime": [
        "cefuroxime", "céfuroxime", "ceftin", "zinnat", "سيفوروكسيم", "زينات",
    ],
    "cefdinir": [
        "cefdinir", "omnicef", "سيفدينير",
    ],
    "ceftriaxone": [
        "ceftriaxone", "rocephin", "rocephine", "rocéphine", "سيفترياكسون", "روسيفين",
    ],
    "cotrimoxazole": [
        "cotrimoxazole", "sulfamethoxazole", "sulfaméthoxazole", "trimethoprim",
        "triméthoprime", "bactrim", "septra", "باكتريم", "كوتريموكسازول",
    ],
    "fluconazole": [
        "fluconazole", "diflucan", "triflucan", "فلوكونازول", "تريفلوكان",
    ],
    "ketoconazole": [
        "ketoconazole", "kétoconazole", "nizoral", "كيتوكونازول",
    ],
    "aciclovir": [
        "acyclovir", "aciclovir", "zovirax", "أسيكلوفير", "زوفيراكس",
    ],
    "valacyclovir": [
        "valacyclovir", "valaciclovir", "valtrex", "zelitrex", "فالاسيكلوفير",
    ],
    "oseltamivir": [
        "oseltamivir", "tamiflu", "أوسيلتاميفير",
    ],
    # Gastroenterology
    "omeprazole": [
        "omeprazole", "oméprazole", "prilosec", "mopral", "zoltum",
        "أوميبرازول", "اوميبرازول", "موبرال",
    ],
    "esomeprazole": [
        "esomeprazole", "ésoméprazole", "nexium", "inexium",
        "إيزوميبرازول", "إينيكسيوم", "اينيكسيوم",
    ],
    "pantoprazole": [
        "pantoprazole", "protonix", "eupantol", "inipomp", "pantozol", "بانتوبرازول",
    ],
    "lansoprazole": [
        "lansoprazole", "prevacid", "lanzor", "ogast", "لانسوبرازول",
    ],
    "famotidine": [
        "famotidine", "pepcid", "فاموتيدين",
    ],
    "ondansetron": [
        "ondansetron", "ondansétron", "zofran", "zophren", "أوندانسيترون", "زوفران",
    ],
    "loperamide": [
        "loperamide", "lopéramide", "imodium", "لوبيراميد", "إيموديوم",
    ],
    "metoclopramide": [
        "metoclopramide", "métoclopramide", "reglan", "primperan", "primpéran",
        "ميتوكلوبراميد", "بريمبيران",
    ],
    "dicyclomine": [
        "dicyclomine", "bentyl", "ديسيكلومين",
    ],
    # Diabetology & Metabolism
    "metformin": [
        "metformin", "metformine", "glucophage", "fortamet", "glumetza", "stagid",
        "ميتفورمين", "جلوكوفاج", "كلوكوفاج",
    ],
    "glipizide": [
        "glipizide", "glucotrol", "غليبيزيد",
    ],
    "glimepiride": [
        "glimepiride", "glimépiride", "amaryl", "غليميبيريد", "أماريل",
    ],
    "pioglitazone": [
        "pioglitazone", "actos", "بيوغليتازون",
    ],
    "sitagliptin": [
        "sitagliptin", "sitagliptine", "januvia", "سيتاغليبتين", "جانوفيا",
    ],
    "empagliflozin": [
        "empagliflozin", "empagliflozine", "jardiance", "إمباغليفلوزين", "جارديانس",
    ],
    "dapagliflozin": [
        "dapagliflozin", "dapagliflozine", "farxiga", "forxiga", "داباغليفلوزين", "فوركسيغا",
    ],
    "insulin_glargine": [
        "insulin glargine", "insuline glargine", "lantus", "toujeo", "basaglar", "abasaglar",
        "أنسولين غلارجين", "لانتوس",
    ],
    # Cardiology, Hypertension, Dyslipidemia & Antithrombotics
    "atorvastatin": [
        "atorvastatin", "atorvastatine", "lipitor", "tahor",
        "أتورفاستاتين", "تاهور", "ليبيتور",
    ],
    "rosuvastatin": [
        "rosuvastatin", "rosuvastatine", "crestor", "روزوفاستاتين", "كريستور",
    ],
    "simvastatin": [
        "simvastatin", "simvastatine", "zocor", "lodales", "سيمفاستاتين",
    ],
    "pravastatin": [
        "pravastatin", "pravastatine", "pravachol", "elisor", "برافاستاتين",
    ],
    "ezetimibe": [
        "ezetimibe", "ézétimibe", "zetia", "ezetrol", "إيزيتيميب",
    ],
    "amlodipine": [
        "amlodipine", "norvasc", "amlor", "أملوديبين", "أملور",
    ],
    "diltiazem": [
        "diltiazem", "cardizem", "tildiem", "ديلتيازيم",
    ],
    "verapamil": [
        "verapamil", "vérapamil", "calan", "isoptine", "فيراباميل",
    ],
    "lisinopril": [
        "lisinopril", "zestril", "prinivil", "ليزينوبريل",
    ],
    "enalapril": [
        "enalapril", "énalapril", "vasotec", "renitec", "إينالابريل",
    ],
    "ramipril": [
        "ramipril", "altace", "triatec", "راميبريل", "ترياتيك",
    ],
    "valsartan": [
        "valsartan", "diovan", "tareg", "فالسارتان", "تاريغ",
    ],
    "losartan": [
        "losartan", "cozaar", "لوسارتان", "كوزار",
    ],
    "irbesartan": [
        "irbesartan", "irbésartan", "avapro", "aprovel", "إيربيسارتان", "أبروفيل",
    ],
    "carvedilol": [
        "carvedilol", "carvédilol", "coreg", "kredex", "كارفيديلول",
    ],
    "bisoprolol": [
        "bisoprolol", "zebeta", "cardensiel", "detensiel", "concor", "بيسوبرولول", "كونكور",
    ],
    "metoprolol": [
        "metoprolol", "métoprolol", "lopressor", "toprol", "ميتوبرولول",
    ],
    "atenolol": [
        "atenolol", "aténolol", "tenormin", "tenormine", "ténormine", "أتينولول",
    ],
    "propranolol": [
        "propranolol", "inderal", "avlocardyl", "بروبرانولول", "أفلوكارديل",
    ],
    "furosemide": [
        "furosemide", "furosémide", "lasix", "lasilix", "فوروسيميد", "لازيليكس",
    ],
    "hydrochlorothiazide": [
        "hydrochlorothiazide", "microzide", "esidrex", "هيدروكلوروثيازيد",
    ],
    "spironolactone": [
        "spironolactone", "aldactone", "سبيرونولاكتون", "ألداكتون",
    ],
    "clopidogrel": [
        "clopidogrel", "plavix", "كلوبيدوغريل", "بلافيكس",
    ],
    "warfarin": [
        "warfarin", "warfarine", "coumadin", "coumadine", "jantoven", "وارفارين", "كومادين",
    ],
    "apixaban": [
        "apixaban", "eliquis", "أبيكسابان", "إليكويس",
    ],
    "rivaroxaban": [
        "rivaroxaban", "xarelto", "ريفاروكسابان", "زاريلتو",
    ],
    "digoxin": [
        "digoxin", "digoxine", "lanoxin", "ديجوكسين",
    ],
    "nitroglycerin": [
        "nitroglycerin", "nitroglycérine", "nitrostat", "trinitrine", "نيتروغليسرين",
    ],
    # Pulmonology, Corticosteroids & Allergology
    "salbutamol": [
        "albuterol", "salbutamol", "ventolin", "ventoline", "proair", "proventil",
        "سالبوتامول", "ألبوتيرول", "فنتولين",
    ],
    "fluticasone": [
        "fluticasone", "flonase", "flovent", "flixotide", "فلوتيكازون",
    ],
    "budesonide": [
        "budesonide", "budésonide", "pulmicort", "symbicort", "بوديزونيد", "سيمبيكورت",
    ],
    "montelukast": [
        "montelukast", "montélukast", "singulair", "مونتيلوكاست", "سينغولير",
    ],
    "prednisolone": [
        "prednisolone", "orapred", "solupred", "بريدنيزولون", "سولوبريد",
    ],
    "prednisone": [
        "prednisone", "deltasone", "rayos", "cortancyl", "بريدنيزون", "كورتانسيل",
    ],
    "dexamethasone": [
        "dexamethasone", "dexaméthasone", "decadron", "ديكساميثازون",
    ],
    "cetirizine": [
        "cetirizine", "cétirizine", "zyrtec", "virlix", "سيتيريزين", "زيرتيك",
    ],
    "loratadine": [
        "loratadine", "claritin", "claritine", "alavert", "لوراتادين", "كلاريتين",
    ],
    "fexofenadine": [
        "fexofenadine", "fexofénadine", "allegra", "telfast", "فيكسوفينادين", "تيلفاست",
    ],
    "diphenhydramine": [
        "diphenhydramine", "benadryl", "ديفينهيدرامين",
    ],
    "hydroxyzine": [
        "hydroxyzine", "vistaril", "atarax", "هيدروكسيزين", "أتاراكس",
    ],
    "benzonatate": [
        "benzonatate", "tessalon", "بنزوناتات",
    ],
    "guaifenesin": [
        "guaifenesin", "mucinex", "غوايفينيسين",
    ],
    # Endocrinology, Neurology, Psychiatry, Rheumatology & Urology
    "levothyroxine": [
        "levothyroxine", "lévothyroxine", "synthroid", "levoxyl", "levothyrox", "euthyrox",
        "ليفوثيروكسين", "ليفوثيروكس",
    ],
    "alprazolam": [
        "alprazolam", "xanax", "ألبرازولام", "زاناكس",
    ],
    "clonazepam": [
        "clonazepam", "clonazépam", "klonopin", "rivotril", "كلونازيبام",
    ],
    "zolpidem": [
        "zolpidem", "ambien", "stilnox", "زولبيديم",
    ],
    "sertraline": [
        "sertraline", "zoloft", "سيرترالين", "زولوفت",
    ],
    "escitalopram": [
        "escitalopram", "lexapro", "seroplex", "cipralex", "إسيتالوبرام", "سيروبليكس",
    ],
    "citalopram": [
        "citalopram", "celexa", "seropram", "سيتالوبرام",
    ],
    "fluoxetine": [
        "fluoxetine", "fluoxétine", "prozac", "فلوكسيتين", "بروزاك",
    ],
    "duloxetine": [
        "duloxetine", "duloxétine", "cymbalta", "دولوكسيتين",
    ],
    "venlafaxine": [
        "venlafaxine", "effexor", "فينلافاكسين",
    ],
    "bupropion": [
        "bupropion", "wellbutrin", "zyban", "بوبروبيون",
    ],
    "trazodone": [
        "trazodone", "desyrel", "ترازودون",
    ],
    "pregabalin": [
        "pregabalin", "prégabaline", "lyrica", "بريغابالين", "ليريكا",
    ],
    "gabapentin": [
        "gabapentin", "gabapentine", "neurontin", "غابابنتين",
    ],
    "lamotrigine": [
        "lamotrigine", "lamictal", "لاموتريجين",
    ],
    "levetiracetam": [
        "levetiracetam", "lévétiracétam", "keppra", "ليفيتيراسيتام",
    ],
    "topiramate": [
        "topiramate", "topamax", "توبيرامات",
    ],
    "allopurinol": [
        "allopurinol", "zyloprim", "zyloric", "ألوبيورينول", "زيلوريك",
    ],
    "colchicine": [
        "colchicine", "colcrys", "colchimax", "كولشيسين",
    ],
    "methotrexate": [
        "methotrexate", "méthotrexate", "trexall", "ميثوتريكسات",
    ],
    "hydroxychloroquine": [
        "hydroxychloroquine", "plaquenil", "هيدروكسي كلوروكين",
    ],
    "tamsulosin": [
        "tamsulosin", "tamsulosine", "flomax", "omexel", "josir", "mecir", "تامسولوسين",
    ],
    "finasteride": [
        "finasteride", "finastéride", "proscar", "propecia", "فيناسترايد",
    ],
    "sildenafil": [
        "sildenafil", "sildénafil", "viagra", "revatio", "سيلدينافيل",
    ],
    "tadalafil": [
        "tadalafil", "cialis", "adcirca", "تادالافيل",
    ],
    "ferrous_sulfate": [
        "ferrous sulfate", "sulfate ferreux", "tardyferon", "tardyféron",
        "feosol", "fumafer", "تارديفيرون", "كبريتات الحديد",
    ],
    "colecalciferol": [
        "cholecalciferol", "colecalciferol", "colécalciférol", "zymad", "uvedose",
        "vitamine d3", "vitamin d3", "فيتامين د",
    ],
}


# Intent classification & cross-lingual OpenFDA 12-section clinical expansion (EN / FR / AR / Darija)
INTENT_DEFINITIONS: List[Tuple[str, List[str], str]] = [
    (
        "pregnancy",
        [
            "pregnancy", "pregnant", "breastfeeding", "breast-feeding", "breast feeding",
            "lactation", "nursing", "teratogenic", "fetal", "fetus", "trimester",
            "grossesse", "enceinte", "femme enceinte", "allaitement", "allaiter",
            "foetus", "fœtus", "trimestre", "7amla", "hamla",
            "الحمل", "حامل", "الرضاعة", "الجنين",
        ],
        "pregnancy pregnant lactation breastfeeding nursing fetal risk trimester grossesse allaitement",
    ),
    (
        "overdosage",
        [
            "overdosage", "overdose", "toxic dose", "toxicity", "poisoning", "antidote",
            "acetylcysteine", "n-acetylcysteine", "naloxone",
            "surdosage", "dose toxique", "intoxication", "trop pris",
            "جرعة زائدة", "فرط الجرعة", "تسمم",
        ],
        "overdosage overdose signs symptoms toxicity management antidote treatment surdosage",
    ),
    (
        "clinical_pharmacology",
        [
            "clinical pharmacology", "pharmacology", "mechanism of action", "pharmacokinetics",
            "pharmacodynamics", "half-life", "metabolism", "how does it work", "how it works",
            "pharmacologie", "pharmacologie clinique", "mécanisme d'action", "mecanisme d'action",
            "pharmacocinétique", "comment agit", "comment fonctionne", "mode d'action",
            "آلية العمل", "الخصائص الدوائية", "كيف يعمل",
        ],
        "clinical pharmacology mechanism of action pharmacokinetics pharmacodynamics receptor inhibition",
    ),
    (
        "overview",
        [
            "chno tidir", "chno kaydir", "chnou kaydir", "ach kaydir", "chkaydir",
            "chno howa", "ma3loumat", "tafassil", "les details", "les détails", "détails", "details",
            "c'est quoi", "c est quoi", "qu'est-ce que", "qu est ce que",
            "quel est le rôle", "quel est son rôle", "monographie", "fiche complète",
            "what is", "what does", "overview", "tell me about", "explain", "purpose",
            "شنو كيدير", "اش كيدير", "ما هو", "ماهو", "ما هي", "ماهي", "تفاصيل", "معلومات عن",
        ],
        "purpose indications usage posology dosage administration contraindications warnings adverse reactions",
    ),
    (
        "indications",
        [
            "used for", "indication", "indications", "indications and usage", "prescribed for",
            "what does it treat", "approved for",
            "à quoi sert", "a quoi sert", "sert à quoi", "sert a quoi", "utilisé pour",
            "utilise pour", "pour quelle maladie", "soigne quoi", "traite quoi",
            "lach kayssla7", "lach kaysla7", "dialach", "dyalach",
            "دواعي الاستعمال", "دواعي الاستخدام", "لماذا يستخدم", "لاش كيصلح", "علاش كيصلح", "لعلاج",
        ],
        "indications and usage purpose therapeutic indications indicated for treatment",
    ),
    (
        "posology",
        [
            "dosage", "dose", "dosing", "posology", "posologie", "dosage and administration",
            "how to take", "how much", "how often", "maximum daily", "directions",
            "comment prendre", "comment le prendre", "combien par jour", "combien de fois",
            "quelle dose", "quel dosage", "mode d'administration",
            "kifach kaytkhad", "kifach nakhdo", "ch7al", "chhal",
            "الجرعة", "طريقة الاستعمال", "كيف يؤخذ", "كيفاش كيتخاد", "شحال",
        ],
        "dosage and administration posology directions recommended adult dose maximum daily",
    ),
    (
        "contraindications",
        [
            "contraindication", "contraindications", "contre-indication", "contre-indications",
            "contre indication", "contre indications", "do not take", "do not use",
            "who should not take", "who cannot take", "ne jamais prendre", "ne pas prendre",
            "interdit", "déconseillé", "mamnou3", "memnou3", "chkoun mayakhdoch",
            "موانع الاستعمال", "يمنع استعماله", "ممنوع", "شكون ماياخدوش",
        ],
        "contraindications contraindicated do not use hypersensitivity allergy contre-indications",
    ),
    (
        "side_effects",
        [
            "side effect", "side effects", "adverse", "adverse reaction", "adverse reactions",
            "undesirable effects", "effets indésirables", "effet indésirable",
            "effets secondaires", "effet secondaire",
            "a3rad", "la3rad", "a3rad janibiya", "adarar", "adrar",
            "الأعراض الجانبية", "الآثار الجانبية", "أعراض", "اعراض", "أضرار",
        ],
        "adverse reactions side effects common adverse reactions effets indésirables",
    ),
    (
        "warnings",
        [
            "precaution", "precautions", "warning", "warnings", "boxed warning", "black box",
            "précautions", "précaution", "mise en garde", "mises en garde", "attention",
            "vigilance", "risque", "risques", "i7tiyatat", "7tiyatat", "tahdirat",
            "تحذيرات", "احتياطات", "مخاطر", "تنبيهات",
        ],
        "warnings and precautions boxed warning special warnings risk monitoring mises en garde",
    ),
    (
        "interactions",
        [
            "interaction", "interactions", "drug interactions", "combine", "combining", "mix", "mixing",
            "associer", "association", "mélanger", "melanger", "prendre avec", "compatible avec",
            "m3a dwa", "tkhlit",
            "تفاعلات", "تفاعل", "التفاعلات الدوائية", "مع دواء",
        ],
        "drug interactions concomitant use coadministration interactions médicamenteuses",
    ),
]

CLINICAL_INTENT_SYNONYMS: List[Tuple[List[str], str]] = [
    (triggers, expansion) for _, triggers, expansion in INTENT_DEFINITIONS
]

PRONOUN_TRIGGERS = re.compile(
    r"\b(it|its|this medication|this drug|this medicine|ce médicament|ce medicament|ce produit|"
    r"ses|son|sa|celui-ci|elle|lui|dialo|dyalo|dialha|dyalha|had dwa|هاد الدواء|هذا الدواء|ديالو|أعراضه|موانعه|جرعته)\b",
    flags=re.IGNORECASE,
)


def alias_matches_text(alias: str, lowered_text: str, normalized_text: str) -> bool:
    norm_alias = normalize_for_match(alias)
    if not norm_alias:
        return False

    if any("\u0600" <= ch <= "\u06FF" for ch in alias):
        return alias in lowered_text

    if len(norm_alias) <= 5:
        pattern = rf"(?<![a-z0-9]){re.escape(norm_alias)}(?![a-z0-9])"
        return re.search(pattern, normalized_text) is not None

    return norm_alias in normalized_text


def extract_drug_mentions(text: str) -> List[str]:
    """Identify canonical drugs referenced in user queries or clinical chunks (accent-insensitive)."""
    if not text:
        return []
    lowered = text.lower()
    normalized = normalize_for_match(text)
    found: List[str] = []
    for canonical, aliases in KNOWN_DRUG_ALIASES.items():
        if any(alias_matches_text(alias, lowered, normalized) for alias in aliases):
            found.append(canonical)

    if "amoxicillin_clavulanate" in found and "amoxicillin" in found:
        has_distinct_amox_brand = (
            alias_matches_text("clamoxyl", lowered, normalized)
            or alias_matches_text("amoxil", lowered, normalized)
            or alias_matches_text("trimox", lowered, normalized)
        )
        if not has_distinct_amox_brand:
            found = [d for d in found if d != "amoxicillin"]

    return found


def detect_query_intents(question: str) -> List[str]:
    """Return ordered list of clinical intents detected in EN / FR / AR / Darija query."""
    lowered = (question or "").lower()
    normalized = normalize_for_match(question)
    matched: List[str] = []
    for intent_name, triggers, _ in INTENT_DEFINITIONS:
        for trig in triggers:
            norm_trig = normalize_for_match(trig)
            if trig in lowered or (norm_trig and norm_trig in normalized):
                matched.append(intent_name)
                break
    return matched


def rewrite_contextual_query(
    question: str,
    conversation_history: List[Tuple[str, str]],
) -> str:
    """
    1. Resolve pronouns ('its contraindications', 'ses effets secondaires', 'موانعه') using prior turns.
    2. Append canonical US/EU drug aliases & OpenFDA 12-section keywords to maximize cross-lingual hybrid recall.
    """
    base_query = question.strip()
    current_drugs = extract_drug_mentions(base_query)

    context_drugs: List[str] = []
    if not current_drugs and conversation_history:
        for _, prev_text in reversed(conversation_history[-6:]):
            prev_drugs = extract_drug_mentions(prev_text)
            if prev_drugs:
                context_drugs = prev_drugs
                break

    expansions: List[str] = []

    if context_drugs and (PRONOUN_TRIGGERS.search(base_query) or len(base_query.split()) <= 10):
        for drug in context_drugs:
            expansions.extend(KNOWN_DRUG_ALIASES[drug][:4])

    for drug in current_drugs:
        expansions.extend(KNOWN_DRUG_ALIASES[drug][:4])

    lowered_q = base_query.lower()
    normalized_q = normalize_for_match(base_query)
    for triggers, expansion_terms in CLINICAL_INTENT_SYNONYMS:
        if any(
            trig in lowered_q or (normalize_for_match(trig) and normalize_for_match(trig) in normalized_q)
            for trig in triggers
        ):
            expansions.append(expansion_terms)

    if not expansions:
        return base_query

    seen_tokens = set(re.findall(r"[\w\u0600-\u06FFÀ-ÿ]+", normalized_q))
    dedup_tokens: List[str] = []
    for phrase in expansions:
        for raw_tok in phrase.split():
            clean_tok = raw_tok.strip(" /(),;")
            norm_tok = normalize_for_match(clean_tok)
            if len(clean_tok) >= 2 and norm_tok and norm_tok not in seen_tokens:
                seen_tokens.add(norm_tok)
                dedup_tokens.append(clean_tok)

    if not dedup_tokens:
        return base_query

    return f"{base_query} [{' '.join(dedup_tokens)}]"
