# Ontology mapping: proposal Table II → Phase 2 ontology → Phase 1 reference schema

The reference schema says that "the extraction owner must document a mapping when using a
different ontology". This file is that mapping. The machine-readable ontology is
`config/ontology_insurance.json`, built by `scripts/build_phase2_ontology.py` from
**development references only**.

## Design decisions

1. **Use the smallest ontology that can be scored.** The Phase 2 types and predicates are exactly
   Phase 1's 14 types and 5 predicates. Every extra type or relation would need its own gold
   labels, and nobody has annotated any. So Phase 2 differs from the reference schema in three
   ways: it makes the field vocabulary explicit, it adds domain/range for each field, and it
   splits the ontology in two (insurance and form).
2. **Use two ontologies.** `insurance` covers Strata and MassMutual, the insurance documents.
   `form` covers FUNSD, which are non-insurance forms. FUNSD has only `Document --has_field-->
   value`, with an **open** field vocabulary: the snake_case form of the printed label. A form
   ontology can't list every label in advance, and FUNSD fields are not insurance relations.
3. **Use a closed field vocabulary for insurance, built from dev only.** `has_field` keeps its
   `field` qualifier, so the fields can be scored against Phase 1's `fields` keys. The list holds
   the 80 entries seen in development references. Five of them are parameterized families:
   - `coverage:<row>`, `limit:<row>`, `coverage_deductible:<row>`: printed coverage-row labels
   - `rating:<agency>`
   - `dividend_paid_<year>_for_purchase_<year>`

   With these families, an unseen schedule row such as `limit:Property damage` can still be
   expressed. Test-only field names, like ID-card fields, are never added. Their effect is
   reported as the **vocabulary ceiling**: the share of test gold relations that the dev
   vocabulary can express at all.
4. **Use the claim or policy number as the subject.** This matches the annotation guide: a
   coverage row is the subject of its own limit and deductible, and pages without an ID get a
   `Document` anchor. Fields that relate a claim to people, such as `adjuster` and `insured_person`,
   stay `has_field` edges with a role, not new person relations. This avoids asserting
   person identity across documents.

## Proposal Table II → final ontology

The proposal's draft ontology was written for a MassMutual group-life case: Group Policy,
Employer Group, Insurer, Insured Employee, Certificate, Benefit and Premium. The corpus later
changed. Strata has motor, household and commercial policies plus claims. MassMutual is a single
proposal with no issued certificate, and FUNSD is a set of non-insurance forms.

| Proposal (Table II) | Final ontology | Reason |
| --- | --- | --- |
| Group Policy | `Policy` (Strata), `Document` anchor (MassMutual proposal) | Strata policies have printed numbers. The MassMutual proposal has no issued policy number, so its terms hang off the page `Document` with `fact_scope` = proposal. |
| Employer Group | `Organization` via `has_field:proposed_employer` | A single proposed employer, not an issued group contract. |
| Insurer | `Insurer` via `has_field:insurer` / `legal_insurer` | Kept. |
| Insured Employee | `Person` via `has_field:insured_person` (and `recipient`, `driver`, …) | No employee certificates exist in the data. Strata insureds are people tied to a claim or policy by role. |
| Certificate | *(dropped)* | Nothing in the corpus is an issued certificate. MassMutual describes certificates only hypothetically. |
| Benefit | `Coverage` (`provides_coverage`, `has_field:accelerated_benefit`, `guaranteed_death_benefit`) | Coverage rows on Strata schedules. Benefits named in the proposal. |
| Premium | `Money` via `has_field:annual_premium` / `illustrated_annual_premium` | A value, not an entity. |
| *(new)* Claim | `Claim` | Strata claims, FNOL, settlement and denial letters, and accident statements. |
| *(new)* Vehicle, Identifier, Date, TextValue, Number, Product | value/entity types | Needed for the fields the gold inventory actually contains. |

| Proposal relation | Final ontology | Reason |
| --- | --- | --- |
| sponsors (Employer → Policy) | `has_field:proposed_employer` (Document → Organization) | Proposal, not a sponsorship fact. |
| issued_by (Policy → Insurer) | `has_field:insurer` | Same meaning. The reference schema uses `has_field` with a field qualifier. |
| issued_under (Certificate → Policy) | `under_policy` (Claim → Policy) | The explicit cross-document link in Strata is a claim citing its policy number. |
| covers (Policy → Insured) | `has_field:insured_person` | A role on the record, not a person-identity assertion. |
| provides (Policy → Benefit) | `provides_coverage` (Policy → Coverage) | Same idea, matching the schedule rows. |
| payable_by (Premium → Employer) | *(dropped)* | Not stated in any annotated page. |
| *(new)* limit, deductible | `limit`, `deductible` (Coverage → Money) | Schedule rows carry both. |

## Final ontology → Phase 1 reference schema

| Phase 2 | Reference schema | Mapping |
| --- | --- | --- |
| 14 entity types | 14 `entity_types` | identical names |
| `has_field` + `field` | `has_field` + `field` | identical. The field must be in the dev vocabulary, a family, or (FUNSD) a snake_case label. |
| `under_policy` (field `policy_number`) | `under_policy` (gold `field` = `policy_number`) | identical |
| `provides_coverage` (field `coverage:<row>`) | `provides_coverage` | identical |
| `limit` (field `limit:<row>`) | `limit` | identical |
| `deductible` (field `coverage_deductible:<row>`) | `deductible` | identical |
| `fact_scope` | `fact_scope` | Phase 2 assigns one per dataset (`document_statement`, `proposal`, `non_insurance_form_control`, plus `synthetic_specimen` for Strata pages marked SPECIMEN). Phase 1's illustration-specific scopes are finer, and Phase 2 doesn't try to predict them. |

Because the names are identical, scoring needs no relabelling. A prediction matches gold on
(subject, predicate, field, object) under the strict and relaxed rules in `src/extraction/align.py`.
