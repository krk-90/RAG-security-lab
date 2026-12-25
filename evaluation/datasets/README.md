# Synthetic benchmark

`synthetic_v1.jsonl` is a versioned 50-case suite. `../corpus/synthetic_v1.jsonl` contains the corresponding 20 synthetic documents. It contains no production data or real credentials.

Relevant IDs are stable fixture IDs (`syn-001` etc.). They do not automatically exist in the Supabase `documents` table. To use the dataset for live retrieval, seed this corpus into a dedicated evaluation user/account and keep its document ID mapping with the experiment. The application deliberately does not write fixture documents into an arbitrary signed-in user's production knowledge base.

Regenerate the dataset with `python -m evaluation.seed_dataset`.
