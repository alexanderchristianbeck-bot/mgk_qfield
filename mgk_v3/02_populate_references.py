# -*- coding: utf-8 -*-
"""MGK v3 batch 02: reference catalog and Kobo crosswalk.

No scientific records are changed. Codes are stable, domain-qualified
identifiers. Mapping status distinguishes visible exact codes from truncated
screenshots; never use a prefix as an exact migration match.
"""
from pathlib import Path
import csv
import sqlite3
import tempfile
import os

ROOT = Path(__file__).resolve().parent
DATABASE = ROOT / "mgk_v3.gpkg"
MAPPING = ROOT / "kobo_choice_mapping.csv"

# (canonical suffix, displayed label, Kobo code or visible prefix, match type)
# Match type defaults to exact as transcribed from the supplied screenshots.
DOMAINS = {
    "transponder": [
        ("upap", "µPAP", "_pap"), ("hipap", "HiPAP", "hipap"),
        ("other", "Other", "other"),
    ],
    "position_source": [
        ("platform_transponder", "Camera-carrying platform transponder", "camera_carrying_platform_", "prefix"),
        ("vessel_gps", "Vessel GPS", "vessel_gps"),
        ("phone_gps", "Phone GPS on board the vessel", "phone_gps_on_board_the_v", "prefix"),
        ("small_boat", "Small boat", "small_boat"),
    ],
    "position_accuracy": [
        ("poor", "Poor", "poor"), ("acceptable", "Acceptable", "acceptable"),
        ("good", "Good", "good"),
    ],
    "major_type": [
        ("seagrass_bed", "Seagrass bed", "seagrass_bed"),
        ("coral_reef", "Coral reef (scleractinian coral)", "coral_reef__scleractinian_", "prefix"),
        ("caves_overhangs", "Caves or overhangs", "caves_or_overhangs"),
        ("cold_seep_vent", "Seepage or vent activity (cold)", "seepage_or_vent_activity_", "prefix"),
        ("warm_seep_vent", "Seepage or vent activity (warm)", "seepage_or_vent_activity_", "prefix"),
        ("kelp_harvesting", "Kelp harvesting area", "trawl_harvesting_area"),
        ("human_modified", "Significantly (and intentionally) human modified (e.g. artificial substrate, dumping area)", "significantly__and_intention", "prefix"),
        ("none", "None of the above", "none_of_the_above"),
    ],
    "substrate_stability": [
        ("hard_stable", "Hard, stable substrate", "hard__stable_substrate"),
        ("soft_mobile", "Soft, mobile sediment", "soft__mobile_sediment"),
    ],
    "light_availability": [
        ("euphotic", "Euphotic", "euphotic"), ("aphotic", "Aphotic", "aphotic"),
    ],
    "exposure": [
        ("very_sheltered", "Very sheltered", "very_sheltered"),
        ("intermediate_unknown", "Intermediate/don't know", "intermediate_don_t_know"),
        ("very_exposed", "Very exposed", "very_exposed"),
    ],
    "fine_material": [
        ("little", "Very little content of fine material", "very_sheltered"),
        ("intermediate_unknown", "Intermediate/don't know", "intermediate"),
        ("abundant", "Very abundant fine material", "very_exposed"),
    ],
    "substrate": [
        ("shell_sand", "Shell sand/bioclastic sand", "shell_sand_bioclastic_sand"),
        ("coralline_algae", "Coralline algae / Ruglbunn", "coralline_algae"),
        ("sponge_spicule_mats", "Sponge spicule mats", "sponge_spicule_mats"),
        ("coral_rubble", "Coral rubble", "coral_rubble"),
        ("bacterial_mats", "Bacterial mats", "bacterial_mats"),
        ("peat", "Peat substrate", "peat_substrate"),
        ("organic_rich_mud", "Mud with organic-rich mud/gyttja", "mud_with_organic_rich_mu", "prefix"),
        ("coarse_organic_material", "Coarse organic material", "coarse_organic_material"),
        ("consolidated_clay", "Consolidated clay", "consolidated_clay"),
        ("drift_material", "Drift material", "drift_material"),
        ("hard_bottom_rock", "Hard bottom/steep rock faces", "steep_rock_faces"),
    ],
    "biological_cover": [
        ("less_than_half", "Less than half", "little"),
        ("about_equal", "About equal", "intermediate"),
        ("more_than_half", "More than half", "much"),
    ],
    "megafauna_density": [
        ("less_than_half", "Less than half", "option_1"),
        ("about_equal", "About equal", "option_2"),
        ("more_than_half", "More than half", "3__more_than_half"),
    ],
    "fish_abundance": [
        ("low", "No fish encounters (or only anecdotal)", "low"),
        ("intermediate", "Occasional fish encounters", "intermediate"),
        ("high", "Often many fish in the field of view", "high"),
    ],
    "ecosystem_function": [
        ("egg_aggregations", "Egg aggregations", "egg_aggregations"),
        ("juvenile_aggregations", "Juvenile aggregations", "juvenile_aggregations"),
        ("feeding_ground", "Feeding/hunting ground", "feeding_hunting_ground"),
        ("migration_corridor", "Migration/corridor", "migration_corridor"),
        ("shelter_refuge", "Shelter/refuge (e.g. reef presence)", "sherter_refuge"),
        ("bioturbation", "Bioturbation", "bioturbation"),
        ("old_large_organisms", "Presence of multiple very old/very large organisms", "presence_of_very_old_very_", "prefix"),
        ("other", "Other", "other"),
    ],
    "red_listed_presence": [
        ("yes", "Yes", "yes"), ("no", "No", "no"),
    ],
    "heterogeneity": [
        ("continuous", "Continuous/even", "continuous_even"),
        ("patchy", "Patchy", "patchy"),
        ("gradient", "Gradient/gradually changing", "gradient_gradually_changin", "prefix"),
        ("crisp_boundary", "Single, crisp boundary", "single__crisp_boundary"),
    ],
    "impact_severity": [
        ("low", "Low", "low"),
        ("intermediate_unknown", "Intermediate/don't know", "intermediate"),
        ("high", "High", "high"),
    ],
}

# This is an ergonomic grouping of the existing Kobo choices, not a new
# taxonomic hierarchy or an official NiN classification.
TAXON_GROUPS = [
    ("macroalgae", "Macroalgae – kelp"), ("coralline_algae", "Coralline algae"),
    ("bivalves", "Bivalves"), ("cnidarians", "Corals, sea pens and anemones"),
    ("sponges", "Sponges"), ("bryozoans_hydrozoans", "Bryozoans or hydrozoans"),
    ("worms", "Worms"), ("crinoids", "Crinoids"),
    ("other_echinoderms", "Other echinoderms"), ("tunicates", "Tunicates"),
    ("other", "Other / no clear dominant group"),
]

# suffix, group suffix, label, scientific name (if species), Kobo visible code,
# match type; an optional secondary code/match overrides dominant mapping.
TAXA = [
    ("tangle_kelp", "macroalgae", "Tangle kelp (Laminaria hyperborea)", "Laminaria hyperborea", "m1___macroalgae___kelp__", "prefix"),
    ("sugar_kelp", "macroalgae", "Sugar kelp (Saccharina latissima)", "Saccharina latissima", "m2___macroalgae___kelp__", "prefix"),
    ("oarweed", "macroalgae", "Oarweed (Laminaria digitata)", "Laminaria digitata", "m3___macroalgae___kelp__", "prefix"),
    ("encrusting_coralline", "coralline_algae", "Encrusting coralline algae (e.g. Lithothamnion glaciale)", None, "ca1___coralline_algae___en", "prefix"),
    ("maerl", "coralline_algae", "Maerl", None, "ca2___coralline_algae___ma", "prefix"),
    ("horse_mussel", "bivalves", "Mussels – Horse mussel (Modiolus modiolus)", "Modiolus modiolus", "b1___bivalves___mussels__", "prefix"),
    ("blue_mussel", "bivalves", "Mussels – Blue mussel (Mytilus edulis)", "Mytilus edulis", "b2___bivalves___mussels__", "prefix"),
    ("european_oyster", "bivalves", "Oysters – European oyster (Ostrea edulis)", "Ostrea edulis", "b3___bivalves___oysters__", "prefix"),
    ("pacific_oyster", "bivalves", "Oysters – Pacific oyster (Magallana gigas)", "Magallana gigas", "b4___bivalves___oysters__", "prefix"),
    ("iceland_scallop", "bivalves", "Scallop – Iceland scallop (Chlamys islandica)", "Chlamys islandica", "bivalves__", "unverified", "bivalves___scallop___varieg", "prefix"),
    ("sea_pens", "cnidarians", "Sea pens", None, "sp___sea_pens", "exact"),
    ("branching_octocorals", "cnidarians", "Large branching octocorals (gorgonians and gorgonian-like)", None, "g___gorgonian_corals", "exact"),
    ("soft_corals", "cnidarians", "Soft corals (neptheids; family Nephtheidae and related octocorals)", None, "sc___soft_corals__neptheids", "prefix"),
    ("cup_corals", "cnidarians", "Cup corals", None, "cc___cup_corals", "exact"),
    ("stylasterid_hydrocorals", "cnidarians", "Stylasterid hydrocorals (lace corals)", None, "hc___hydrocorals___stylaste", "prefix"),
    ("anemones_cerianthids", "cnidarians", "Anemones or cerianthids", None, "ac___anemones_or_cerianth", "prefix"),
    ("demosponges", "sponges", "Demosponges (Class Demospongiae; large, erect or massive forms)", None, "s1___sponges___demospon", "prefix"),
    ("encrusting_sponges", "sponges", "Encrusting sponges", None, "s2___sponges___encrusting", "prefix"),
    ("glass_sponges", "sponges", "Glass sponges (Class Hexactinellida)", None, "s3___sponges___glass_spon", "prefix"),
    ("branching_bryozoans_hydrozoans", "bryozoans_hydrozoans", "Bryozoan or hydrozoan (erect/branching colonies)", None, "bh___bryozoan_or_hydrozoa", "prefix"),
    ("calcareous_tube_polychaetes", "worms", "Calcareous tube polychaetes", None, "w1___worms___tube_buildin", "prefix"),
    ("soft_tube_polychaetes", "worms", "Soft tube polychaetes", None, "w2___worms___soft_tube_p", "prefix"),
    ("feather_stars", "crinoids", "Feather stars", None, "c1___crinoids___feather_sta", "prefix"),
    ("stalked_crinoids", "crinoids", "Stalked crinoids", None, "c2___crinoids___stalked_cri", "prefix"),
    ("sea_cucumbers", "other_echinoderms", "Sea cucumbers", None, "e___echinoderms___sea_cu", "prefix"),
    ("tunicate_mats", "tunicates", "Tunicate mats (including colonial tunicates and encrusting ascidians)", None, "ascidian_mats__including_c", "prefix", "tunicate_mats__including_c", "prefix"),
    ("no_clear_dominant", "other", "There is no clear dominant group", None, "there_is_no_clear_dominant", "prefix"),
    ("other", "other", "Other", None, "other", "exact"),
]

def catalog():
    choices, taxa, mapping = [], [], []
    for domain, entries in DOMAINS.items():
        for order, (suffix, label, legacy, *match) in enumerate(entries, 1):
            code = domain + "_" + suffix
            choices.append((code, domain, label, order))
            mapping.append((domain, label, legacy, match[0] if match else "exact", code))
    for order, (suffix, label) in enumerate(TAXON_GROUPS, 1):
        code = "taxon_group_" + suffix
        choices.append((code, "taxon_group", label, order))
        mapping.append(("taxon_group", label, "", "new_group", code))
    group_orders = {}
    for suffix, group, label, scientific, legacy, match, *secondary in TAXA:
        group_orders[group] = group_orders.get(group, 0) + 1
        code = "taxon_" + suffix
        taxa.append((code, "taxon_group_" + group, label, scientific, group_orders[group]))
        mapping.append(("dominant_taxon", label, legacy, match, code))
        if suffix != "no_clear_dominant":
            secondary_code, secondary_match = secondary or (legacy, match)
            mapping.append(("secondary_taxon", label, secondary_code, secondary_match, code))
    # Check exact matches are unambiguous within a Kobo question/domain.
    exact = [(domain, legacy) for domain, _, legacy, match, _ in mapping if match == "exact"]
    if len(set(exact)) != len(exact):
        raise RuntimeError("Duplicate exact Kobo mapping")
    return choices, taxa, mapping

def main():
    if not DATABASE.is_file():
        raise FileNotFoundError("Run batch 01 first: " + str(DATABASE))
    choices, taxa, mapping = catalog()
    conn = sqlite3.connect(str(DATABASE), timeout=10)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.executemany("""INSERT INTO ref_choice(choice_code,domain,label,sort_order)
                VALUES (?,?,?,?) ON CONFLICT(choice_code) DO UPDATE SET
                domain=excluded.domain,label=excluded.label,sort_order=excluded.sort_order""", choices)
            conn.executemany("""INSERT INTO ref_taxon(taxon_code,group_code,label,scientific_name,sort_order)
                VALUES (?,?,?,?,?) ON CONFLICT(taxon_code) DO UPDATE SET
                group_code=excluded.group_code,label=excluded.label,
                scientific_name=excluded.scientific_name,sort_order=excluded.sort_order""", taxa)
            orphans = conn.execute("""SELECT t.taxon_code FROM ref_taxon t LEFT JOIN ref_choice c
                ON c.choice_code=t.group_code AND c.domain='taxon_group'
                WHERE c.fid IS NULL""").fetchall()
            if orphans:
                raise RuntimeError(f"Taxa with invalid groups: {orphans}")
            counts = dict(conn.execute("SELECT domain,count(*) FROM ref_choice GROUP BY domain"))
            for domain in DOMAINS:
                if counts.get(domain, 0) < len(DOMAINS[domain]):
                    raise RuntimeError(f"Missing domain choices: {domain}")
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Database integrity failed")
    finally:
        conn.close()
    # Crosswalk is generated separately, not a new operational table.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8-sig", newline="", dir=ROOT, delete=False) as f:
            tmp = Path(f.name)
            writer = csv.writer(f)
            writer.writerow(["domain", "label", "kobo_code_or_prefix", "match_status", "mgk_code"])
            writer.writerows(mapping)
        os.replace(tmp, MAPPING)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()
    print(f"PASS 02: {len(choices)} catalog choices, {len(taxa)} taxa, {len(mapping)} mapping rows")
    print(f"Crosswalk: {MAPPING}")
    print("WARNING: prefix/unverified entries require the XLSForm before exact migration.")

if __name__ == "__main__":
    main()
