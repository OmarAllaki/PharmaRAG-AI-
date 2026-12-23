"""Bootstrap official pharmaceutical leaflets (ANSM, EMA, FDA, WHO, Moroccan MoH DMP) and default users."""

import logging
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.security import hash_password
from app.models.entities import Document, Medication, User
from app.rag.pipeline import ingest_pharmaceutical_document

logger = logging.getLogger("pharmarag.seed")


SEED_MONOGRAPHS = [
    {
        "brand_name": "Doliprane",
        "generic_name": "Paracetamol (Acetaminophen)",
        "active_ingredients": ["Paracetamol"],
        "therapeutic_class": "Analgesic & Antipyretic (Anilides)",
        "dosage_forms": "500 mg, 1000 mg oral tablets / capsules",
        "authority": "ANSM",
        "publication_date": "2025-03-15",
        "version": "ANSM-RCP-2025.3",
        "language": "en",
        "source_url": "https://base-donnees-publique.medicaments.gouv.fr/",
        "filename": "ANSM_Doliprane_Paracetamol_RCP_2025.txt",
        "title": "Doliprane (Paracetamol 500 mg / 1000 mg) — ANSM Official Summary of Product Characteristics",
        "leaflet_text": """Brand Name: Doliprane
Generic Name: Paracetamol (Acetaminophen)
Active Ingredients: Paracetamol

Indications
Doliprane (Paracetamol / Paracétamol / باراسيتامول) is indicated for the symptomatic treatment of mild to moderate pain (headache, dental pain, musculoskeletal pain, dysmenorrhea) and febrile conditions (fever) in adults and adolescents.

Posology & Dosage
Documented adult reference posology in official ANSM leaflet: 500 mg to 1000 mg per intake, spaced at least 4 to 6 hours apart. The maximum daily dose of Paracetamol in adults weighing over 50 kg must generally not exceed 3000 mg (3 g) per day without medical prescription, and never exceed 4000 mg (4 g) per 24 hours taking into account all medicines containing Paracetamol. In severe renal insufficiency, minimum interval between doses is 8 hours.

Contraindications
Hypersensitivity to Paracetamol or any excipient. Severe hepatocellular insufficiency or active decompensated liver disease (insuffisance hépatocellulaire sévère).

Warnings & Precautions
To avoid risk of severe hepatotoxic overdose, verify that no other concurrent over-the-counter or prescription medicines contain Paracetamol (acetaminophen). Use with strict medical caution in patients with chronic alcoholism, malnutrition, weight below 50 kg, Gilbert syndrome, or severe renal/hepatic impairment. Acute overdose above 150 mg/kg can cause irreversible cytolytic hepatitis and hepatic necrosis requiring urgent hospital N-acetylcysteine administration.

Drug Interactions
Oral anticoagulants (warfarin, vitamin K antagonists): taking Paracetamol at maximum doses (4 g/day) for at least 4 days may increase INR and bleeding risk; closer INR monitoring is required. Flucloxacillin: concurrent administration carries risk of high anion gap metabolic acidosis (HAGMA). Hepatotoxic enzyme-inducing drugs and chronic alcohol increase hepatotoxicity risk.

Side Effects
Rare: hypersensitivity reactions, skin rash, urticaria, erythema. Very rare: thrombocytopenia, leukopenia, neutropenia, anaphylactic shock, angioedema, and severe cutaneous adverse reactions (Stevens-Johnson syndrome, toxic epidermal necrolysis, acute generalized exanthematous pustulosis). Hepatic transaminase elevation at high doses.""",
    },
    {
        "brand_name": "Advil",
        "generic_name": "Ibuprofen",
        "active_ingredients": ["Ibuprofen"],
        "therapeutic_class": "Non-Steroidal Anti-Inflammatory Drug (NSAID)",
        "dosage_forms": "200 mg, 400 mg coated tablets",
        "authority": "FDA",
        "publication_date": "2025-01-20",
        "version": "FDA-SPL-2025.1",
        "language": "en",
        "source_url": "https://dailymed.nlm.nih.gov/",
        "filename": "FDA_Advil_Ibuprofen_Monograph_2025.txt",
        "title": "Advil / Nurofen (Ibuprofen 200 mg / 400 mg) — FDA Official Prescribing & Leaflet Information",
        "leaflet_text": """Brand Name: Advil
Generic Name: Ibuprofen
Active Ingredients: Ibuprofen

Indications
Advil (Ibuprofen / Ibuprofène / إيبوبروفين) is a non-steroidal anti-inflammatory drug (NSAID) indicated for short-term symptomatic relief of headache, migraine, dental pain, dysmenorrhea, muscular aches, arthritic inflammation, and fever.

Posology & Dosage
Documented adult OTC reference information: 200 mg to 400 mg orally every 4 to 6 hours with food or milk to minimize gastrointestinal irritation. Maximum OTC daily dosage in adults is 1200 mg per 24 hours unless explicitly directed under physician supervision (maximum prescription limit up to 2400 mg/day). Use the lowest effective dose for the shortest duration.

Contraindications
Known hypersensitivity to Ibuprofen, aspirin, or other NSAIDs (history of asthma, bronchospasm, urticaria, or rhinitis triggered by NSAIDs). Active or recurrent peptic ulcer, gastrointestinal hemorrhage, or perforation. Severe heart failure, severe hepatic failure, or severe renal failure. Third trimester of pregnancy (from month 6 / week 24 of gestation onward due to fetal cardiopulmonary and renal toxicity). Peri-operative pain in coronary artery bypass graft (CABG) surgery.

Warnings & Precautions
Cardiovascular Thrombotic Risk: NSAIDs may cause increased risk of serious cardiovascular thrombotic events, myocardial infarction, and stroke. Gastrointestinal Risk: NSAIDs increase risk of serious GI ulceration, bleeding, and perforation, which can occur without warning symptoms, especially in elderly patients. Avoid in varicella (chickenpox) due to severe skin infection risk. Monitor renal function in dehydrated or elderly patients.

Drug Interactions
Anticoagulants (warfarin, apixaban, rivaroxaban, heparin) and antiplatelets/SSRIs: markedly increases risk of severe gastrointestinal and systemic hemorrhage. Low-dose aspirin: Ibuprofen may competitively inhibit antiplatelet cardioprotective effect of low-dose aspirin. ACE inhibitors, ARBs, and diuretics: reduced antihypertensive efficacy and increased acute kidney injury risk. Lithium and Methotrexate: Ibuprofen decreases renal clearance, increasing lithium and methotrexate toxicity.

Side Effects
Common: dyspepsia, abdominal pain, nausea, heartburn, diarrhea, dizziness. Uncommon: gastritis, peptic ulcer, headache, skin rash, pruritus. Rare/Serious: gastrointestinal hemorrhage or perforation, acute renal failure, interstitial nephritis, hypertension, fluid retention, hepatotoxicity, aseptic meningitis, and severe exfoliative dermatitis (DRESS, Stevens-Johnson syndrome).""",
    },
    {
        "brand_name": "Clamoxyl",
        "generic_name": "Amoxicillin",
        "active_ingredients": ["Amoxicillin trihydrate"],
        "therapeutic_class": "Beta-Lactam Penicillin Antibiotic",
        "dosage_forms": "500 mg, 1000 mg (1 g) capsules and dispersible tablets",
        "authority": "EMA",
        "publication_date": "2024-11-10",
        "version": "EMA-SmPC-2024.4",
        "language": "en",
        "source_url": "https://www.ema.europa.eu/",
        "filename": "EMA_Clamoxyl_Amoxicillin_SmPC_2024.txt",
        "title": "Clamoxyl (Amoxicillin 500 mg / 1 g) — EMA Official Summary of Product Characteristics",
        "leaflet_text": """Brand Name: Clamoxyl
Generic Name: Amoxicillin
Active Ingredients: Amoxicillin trihydrate

Indications
Clamoxyl (Amoxicillin / Amoxicilline / أموكسيسيلين) is a broad-spectrum aminopenicillin antibiotic indicated for bacterial infections caused by susceptible organisms: acute bacterial sinusitis, acute otitis media, acute streptococcal tonsillitis and pharyngitis, community-acquired pneumonia, acute exacerbations of chronic bronchitis, acute cystitis, asymptomatic bacteriuria in pregnancy, acute pyelonephritis, dental abscess with spreading cellulitis, Helicobacter pylori eradication (in combination therapy), and early Lyme disease. Antibiotics are ineffective against viral infections such as common cold or influenza.

Posology & Dosage
Prescription-only antibiotic; dosage depends strictly on infection site, pathogen susceptibility, patient age, weight, and renal function. Documented adult reference range in EMA SmPC typically spans 500 mg every 8 hours to 1 g (1000 mg) every 8 to 12 hours according to clinical indication. Dose adjustment is mandatory in patients with glomerular filtration rate (GFR) below 30 ml/min.

Contraindications
Hypersensitivity to Amoxicillin, to any penicillin, or to any excipient. History of a severe immediate hypersensitivity reaction (e.g., anaphylaxis) to another beta-lactam agent (cephalosporin, carbapenem, or monobactam).

Warnings & Precautions
Serious and occasionally fatal hypersensitivity reactions (anaphylactoid reactions and severe cutaneous adverse reactions) have been reported; discontinue immediately and seek emergency medical care if allergic symptoms occur. Avoid Amoxicillin if infectious mononucleosis (Epstein-Barr virus) is suspected due to high incidence of morbilliform skin rash. Clostridioides difficile-associated diarrhea (pseudomembranous colitis) may occur during or after antibiotic therapy.

Drug Interactions
Methotrexate: penicillins reduce renal tubular secretion of Methotrexate, causing potential severe hematologic and gastrointestinal toxicity. Allopurinol: co-administration significantly increases likelihood of allergic skin reactions. Oral anticoagulants (warfarin, acenocoumarol): prolongation of prothrombin time / INR reported; closely monitor INR. Probenecid: decreases renal tubular secretion of Amoxicillin, elevating serum levels.

Side Effects
Common: diarrhea, nausea, skin rash. Uncommon: vomiting, urticaria, pruritus. Very rare / Serious: mucocutaneous candidiasis, reversible leukopenia, thrombocytopenia, hemolytic anemia, anaphylaxis, angioedema, antibiotic-associated colitis, interstitial nephritis, crystalluria, and hepatitis / cholestatic jaundice.""",
    },
    {
        "brand_name": "Glucophage",
        "generic_name": "Metformin Hydrochloride",
        "active_ingredients": ["Metformin hydrochloride"],
        "therapeutic_class": "Antidiabetic (Biguanide)",
        "dosage_forms": "500 mg, 850 mg, 1000 mg film-coated tablets",
        "authority": "WHO",
        "publication_date": "2025-02-01",
        "version": "WHO-EML-23.1",
        "language": "en",
        "source_url": "https://list.essentialmeds.org/",
        "filename": "WHO_Glucophage_Metformin_Monograph_2025.txt",
        "title": "Glucophage (Metformin Hydrochloride 500 mg / 850 mg / 1000 mg) — WHO Essential Medicines Reference",
        "leaflet_text": """Brand Name: Glucophage
Generic Name: Metformin Hydrochloride
Active Ingredients: Metformin hydrochloride

Indications
Glucophage (Metformin / Metformine / ميتفورمين) is a first-line oral biguanide antihyperglycemic medication indicated for the management of type 2 diabetes mellitus, particularly in overweight patients, when dietary management and physical exercise alone do not result in adequate glycemic control. May be used as monotherapy or in combination with other antidiabetic agents or insulin under physician supervision.

Posology & Dosage
Prescription-only therapy titrated gradually by a physician to improve gastrointestinal tolerability. Documented starting adult posology in official monograph is typically 500 mg or 850 mg taken 2 to 3 times daily during or after meals. Maximum documented daily dose in adults with normal renal function is 3000 mg (3 g) divided into 3 intakes (or 2000 mg/day in several national guidelines). Renal function (eGFR) must be assessed prior to initiation and monitored regularly; contraindicated if eGFR < 30 ml/min/1.73m2.

Contraindications
Hypersensitivity to Metformin. Any type of acute metabolic acidosis (such as lactic acidosis, diabetic ketoacidosis) or diabetic pre-coma. Severe renal failure (eGFR < 30 ml/min/1.73m2). Acute conditions with potential to alter renal function (dehydration, severe infection, shock). Decompensated heart failure, respiratory failure, recent myocardial infarction, hepatic insufficiency, acute alcohol intoxication, or alcoholism.

Warnings & Precautions
Lactic Acidosis: a very rare but serious metabolic complication with high mortality in absence of prompt hospital treatment, characterized by acidotic dyspnea, abdominal pain, muscle cramps, asthenia, and hypothermia. Risk rises with acute worsening of renal function, cardiorespiratory illness, or sepsis. Long-term Metformin use is associated with decreased Vitamin B12 serum levels; periodic hematologic/B12 monitoring is advised.

Drug Interactions
Iodinated contrast media: intravascular administration of iodinated contrast agents may lead to contrast-induced nephropathy, resulting in Metformin accumulation and lactic acidosis. Metformin must be discontinued prior to or at the time of the imaging procedure and not restarted until at least 48 hours after, provided renal function has been re-evaluated and found stable. Alcohol: acute alcohol intoxication increases lactic acidosis risk. Organic cation transporter-2 (OCT2) inhibitors (cimetidine, dolutegravir, ranolazine, trimethoprim) increase Metformin plasma exposure.

Side Effects
Very common: gastrointestinal symptoms including nausea, vomiting, diarrhea, abdominal pain, and loss of appetite (most frequent during therapy initiation and reduced by taking tablets with meals). Common: taste disturbance (metallic taste), Vitamin B12 decrease/deficiency. Very rare: lactic acidosis, liver function test abnormalities, hepatitis, erythema, pruritus.""",
    },
    {
        "brand_name": "Mopral",
        "generic_name": "Omeprazole",
        "active_ingredients": ["Omeprazole"],
        "therapeutic_class": "Proton Pump Inhibitor (PPI)",
        "dosage_forms": "10 mg, 20 mg, 40 mg gastro-resistant capsules",
        "authority": "MOROCCO_MOH",
        "publication_date": "2025-01-12",
        "version": "DMP-MA-2025.1",
        "language": "fr",
        "source_url": "https://dmp.sante.gov.ma/",
        "filename": "Morocco_MoH_DMP_Mopral_Omeprazole_2025.txt",
        "title": "Mopral (Omeprazole 20 mg) — Moroccan Ministry of Health (DMP) & Official Leaflet Monograph",
        "leaflet_text": """Brand Name: Mopral
Generic Name: Omeprazole
Active Ingredients: Omeprazole

Indications
Mopral (Omeprazole / Oméprazole / أوميبرازول) est un inhibiteur de la pompe à protons (IPP / Proton Pump Inhibitor) indiqué dans le traitement des ulcères duodénaux et gastriques, de l'œsophagite par reflux gastro-œsophagien (GERD / RGO), la prévention des ulcères gastro-duodénaux induits par les AINS chez les patients à risque, l'éradication de Helicobacter pylori en association avec une antibiothérapie appropriée, et le syndrome de Zollinger-Ellison.

Posology & Dosage
Posologie documentée dans la notice officielle (adulte) : généralement 20 mg une fois par jour le matin, de préférence avant le repas, avalé entier avec un verre d'eau sans mâcher ni écraser les microgranules gastro-résistants (10 mg à 40 mg selon l'indication médicale).

Contraindications
Hypersensibilité à l'oméprazole, aux benzimidazoles substitués ou à l'un des excipients. L'oméprazole ne doit pas être administré de façon concomitante avec le nelfinavir (contre-indication absolue).

Warnings & Precautions
En présence de tout symptôme d'alarme (perte de poids involontaire importante, vomissements récurrents, dysphagie, hématémèse ou méléna), l'éventualité d'une lésion gastrique maligne doit être écartée car le traitement peut atténuer les symptômes et retarder le diagnostic. L'utilisation prolongée d'IPP peut être associée à une hypomagnésémie sévère, une carence en vitamine B12, un risque légèrement accru de fractures ostéoporotiques (hanche, poignet, rachis), de lupus érythémateux cutané subaigu et d'infections gastro-intestinales (Salmonella, Campylobacter, Clostridioides difficile).

Drug Interactions
Clopidogrel (Plavix) : interaction pharmacocinétique/pharmacodynamique majeure via l'inhibition du CYP2C19. L'association oméprazole + clopidogrel réduit l'exposition au métabolite actif du clopidogrel et diminue l'inhibition plaquettaire ; l'usage concomitant est déconseillé. Nelfinavir et Atazanavir : réduction marquée des concentrations plasmatiques des antirétroviraux. Digoxine, méthotrexate à haute dose, phénytoïne, warfarine et tacrolimus : surveillance clinique et biologique requise.

Side Effects
Effets indésirables fréquents (Common side effects) : céphalées (headache), douleurs abdominales, constipation, diarrhée, flatulences, nausées/vomissements, polypes des glandes fundiques (bénins). Peu fréquents : insomnie, étourdissements, élévation des enzymes hépatiques, dermatite. Rares / Très rares : leucopénie, thrombopénie, hyponatrémie, hypomagnésémie, néphrite tubulo-interstitielle, syndrome de Stevens-Johnson.""",
    },
    {
        "brand_name": "Tahor",
        "generic_name": "Atorvastatin",
        "active_ingredients": ["Atorvastatin calcium trihydrate"],
        "therapeutic_class": "Lipid-Modifying Agent (HMG-CoA Reductase Inhibitor / Statin)",
        "dosage_forms": "10 mg, 20 mg, 40 mg, 80 mg film-coated tablets",
        "authority": "EMA",
        "publication_date": "2025-02-18",
        "version": "EMA-SmPC-2025.2",
        "language": "en",
        "source_url": "https://www.ema.europa.eu/",
        "filename": "EMA_Tahor_Lipitor_Atorvastatin_SmPC_2025.txt",
        "title": "Tahor / Lipitor (Atorvastatin 10 mg – 80 mg) — EMA Official Summary of Product Characteristics",
        "leaflet_text": """Brand Name: Tahor
Generic Name: Atorvastatin
Active Ingredients: Atorvastatin calcium trihydrate

Indications
Tahor / Lipitor (Atorvastatin / Atorvastatine / أتورفاستاتين) is indicated as an adjunct to diet for reduction of elevated total cholesterol, LDL-cholesterol, apolipoprotein B, and triglycerides in adults, adolescents, and children aged 10 years or older with primary hypercholesterolemia, heterozygous or homozygous familial hypercholesterolemia, or mixed hyperlipidemia, and for prevention of cardiovascular events in patients estimated to have a high risk for a first cardiovascular event.

Posology & Dosage
Prescription-only therapy following cholesterol-lowering diet. Documented usual starting dose in official EMA SmPC is 10 mg once daily orally at any time of day with or without food; dose adjustments are made at intervals of 4 weeks or more by a physician up to a maximum daily dose of 80 mg once daily.

Contraindications
Hypersensitivity to Atorvastatin or any excipient. Active liver disease or unexplained persistent elevations of serum transaminases exceeding 3 times the upper limit of normal. Pregnancy, breast-feeding, and in women of child-bearing potential not using appropriate contraceptive measures. Concomitant treatment with glecaprevir/pibrentasvir antiviral therapy.

Warnings & Precautions
Skeletal Muscle Effects (Myopathy and Rhabdomyolysis): Atorvastatin, like other HMG-CoA reductase inhibitors, may affect skeletal muscle and cause myalgia, myositis, and myopathy that may progress to life-threatening rhabdomyolysis characterized by creatine kinase (CK) levels > 10x ULN, myoglobinemia, and myoglobinuria leading to acute renal failure. Patients must promptly report unexplained muscle pain, tenderness, or weakness, especially if accompanied by malaise or fever. Liver function tests should be performed before initiation and periodically thereafter.

Drug Interactions
Potent CYP3A4 inhibitors (clarithromycin, erythromycin, itraconazole, ketoconazole, voriconazole, posaconazole, HIV protease inhibitors), ciclosporin, gemfibrozil/fibrates, colchicine, and fusidic acid markedly increase Atorvastatin plasma concentrations and risk of severe myopathy/rhabdomyolysis (systemic fusidic acid must not be co-administered with statins). Large quantities of grapefruit juice (jus de pamplemousse) increase Atorvastatin exposure and should be avoided. Warfarin and digoxin require monitoring on initiation.

Side Effects
Common: nasopharyngitis, allergic reactions, hyperglycemia, headache, pharyngolaryngeal pain, epistaxis, constipation, flatulence, dyspepsia, nausea, diarrhea, myalgia, arthralgia, muscle spasms, pain in extremity, abnormal liver function test, blood creatine kinase increased. Rare / Very rare: myopathy, myositis, rhabdomyolysis, tendonopathy, cholestasis, hepatic failure, anaphylaxis.""",
    },
]


def seed_initial_data(db: Session) -> None:
    """Idempotent bootstrap of admin/demo accounts and official reference leaflets."""
    settings = get_settings()

    admin = db.query(User).filter(User.email == settings.INITIAL_ADMIN_EMAIL.lower()).first()
    if admin is None:
        admin = User(
            email=settings.INITIAL_ADMIN_EMAIL.lower(),
            hashed_password=hash_password(settings.INITIAL_ADMIN_PASSWORD),
            full_name="Dr. Admin — PharmaRAG Clinical Lead",
            role="admin",
            preferred_language="en",
            is_active=True,
        )
        db.add(admin)
        db.flush()
        logger.info("Seeded default administrator account: %s", admin.email)

    pharmacist_email = "pharmacist@pharmarag.ai"
    pharmacist = db.query(User).filter(User.email == pharmacist_email).first()
    if pharmacist is None:
        pharmacist = User(
            email=pharmacist_email,
            hashed_password=hash_password("PharmaDemo2026!"),
            full_name="Sarah Bennani, PharmD",
            role="pharmacist",
            preferred_language="fr",
            is_active=True,
        )
        db.add(pharmacist)
        db.commit()
        logger.info("Seeded demo pharmacist account: %s", pharmacist_email)
    else:
        db.commit()

    existing_docs = db.query(Document).count()
    if existing_docs > 0:
        return

    logger.info("Indexing %d official pharmaceutical seed monographs into RAG vector store...", len(SEED_MONOGRAPHS))
    for item in SEED_MONOGRAPHS:
        sections_map = {}
        from app.rag.extractor import segment_into_clinical_sections

        sections_map = segment_into_clinical_sections(item["leaflet_text"])
        med = Medication(
            brand_name=item["brand_name"],
            generic_name=item["generic_name"],
            active_ingredients=item["active_ingredients"],
            therapeutic_class=item["therapeutic_class"],
            dosage_forms=item["dosage_forms"],
            indications=sections_map.get("Indications", ""),
            posology=sections_map.get("Posology & Dosage", ""),
            contraindications=sections_map.get("Contraindications", ""),
            warnings_precautions=sections_map.get("Warnings & Precautions", ""),
            interactions=sections_map.get("Drug Interactions", ""),
            side_effects=sections_map.get("Side Effects", ""),
            primary_source_authority=item["authority"],
            language=item["language"],
        )
        db.add(med)
        db.flush()

        ingest_pharmaceutical_document(
            db=db,
            filename=item["filename"],
            file_bytes=item["leaflet_text"].encode("utf-8"),
            title=item["title"],
            source_authority=item["authority"],
            source_url=item["source_url"],
            publication_date=item["publication_date"],
            version=item["version"],
            language=item["language"],
            uploaded_by=admin.id,
            linked_medication=med,
        )

    logger.info("Completed initial pharmaceutical knowledge base seeding.")
