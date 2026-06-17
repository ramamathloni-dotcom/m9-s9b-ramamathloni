"""KG critic verifier — four-stage cascade."""
from __future__ import annotations

from .verdict import Verdict


# ─── Course-provided constant — do NOT modify. ───────────────────────
SCHEMA_CONSTRAINTS: dict[str, tuple[str, str]] = {
    "USES_INGREDIENT":    ("Recipe", "Ingredient"),
    "OF_CUISINE":         ("Recipe", "Cuisine"),
    "BY_AUTHOR":          ("Recipe", "Author"),
    "REQUIRES_TECHNIQUE": ("Recipe", "Technique"),
}


def _labels_of(driver, node_id: str) -> list[str]:
    """Course-provided helper. Return the non-:Entity labels of the node
    with the given id, or [] if the node does not exist. Uses
    parameterized Cypher (never f-string interpolation)."""
    with driver.session() as session:
        result = session.run(
            "MATCH (n:Entity {id: $id}) RETURN [l IN labels(n) WHERE l <> 'Entity'] AS labels",
            id=node_id,
        )
        row = result.single()
        return list(row["labels"]) if row else []


def verify_claim(driver, claim: tuple[str, str, str]) -> Verdict:
    """Adjudicate a (subject_id, predicate, object_id) claim against the
    recipes graph via the four-stage cascade.
    """
    subject_id, predicate, object_id = claim

    with driver.session() as session:
        
        # =========================================================
        # Stage 1: Direct EXISTS
        # =========================================================
        if predicate == "type":
            # Reflexive case for 'type' claims (depth-0)
            if subject_id == object_id:
                return Verdict("supported", [(subject_id, object_id)], 1.0)
        else:
            # Check if the predicate is a valid relationship type
            if predicate in SCHEMA_CONSTRAINTS:
                query1 = f"""
                MATCH (h:Entity {{id: $subject_id}})-[:{predicate}]->(t:Entity {{id: $object_id}})
                RETURN h.id, t.id LIMIT 1
                """
                # Use parameterized Cypher for subject_id and object_id
                result1 = session.run(query1, subject_id=subject_id, object_id=object_id).data()
                if result1:
                    return Verdict("supported", [(subject_id, object_id)], 1.0)

        # =========================================================
        # Stage 2: Hierarchical entailment via [:SUBCLASS_OF*1..]
        # =========================================================
        # This stage applies ONLY to the "type" predicate
        if predicate == "type":
            query2 = """
            MATCH path = (h:Entity {id: $subject_id})-[:SUBCLASS_OF*1..]->(t:Entity {id: $object_id})
            RETURN [n IN nodes(path) | n.id] AS chain LIMIT 1
            """
            result2 = session.run(query2, subject_id=subject_id, object_id=object_id).data()
            if result2:
                chain = result2[0]["chain"]
                return Verdict("entailed", [tuple(chain)], 0.7)

        # =========================================================
        # Stage 3: Domain/range violation detection
        # =========================================================
        # Skip "type" claims; validate relationships against SCHEMA_CONSTRAINTS
        if predicate != "type" and predicate in SCHEMA_CONSTRAINTS:
            expected_source, expected_target = SCHEMA_CONSTRAINTS[predicate]
            
            source_labels = _labels_of(driver, subject_id)
            target_labels = _labels_of(driver, object_id)
            
            # If actual labels do not match expected labels, it's structurally impossible
            if (expected_source not in source_labels) or (expected_target not in target_labels):
                return Verdict("contradicted", [(subject_id, object_id)], 0.8)

        # =========================================================
        # Stage 4: Abstain (the honest "no")
        # =========================================================
        # None of the prior stages fired
        return Verdict("unsupported", [], 0.5)