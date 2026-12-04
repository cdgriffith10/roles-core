---
name: pretrained
description: Adapting a model someone else trained, for text, images, audio or few labels. Prompting, embeddings, LoRA and fine-tuning.
---

- Climb, and stop at the first rung that meets the target: prompt a model, with examples if needed; frozen embeddings with a logistic probe; LoRA; full fine-tune. Label count sets the start, roughly: none, prompt; dozens, examples or a probe; thousands, LoRA.
- Score each rung on one human-labeled gold set, built as ~/.claude/roles/analyst/skills/unstructured-features/SKILL.md says.
- Check the licence and the data path first. Client and private data stay on Drake's machines unless Drake approves an outside API; open weights run on the Studio.
- Match what the checkpoint trained with: tokenizer, image size and normalization, audio sample rate, query and passage prefixes. Count the rows past the max length, because truncation drops their tails without a warning.
- A public benchmark may sit in the model's training data. Score on your own rows, the newer the better.
- Before a long fine-tune, overfit 32 examples. Loss that stays high means a bug in the pipeline.
- Start near 2e-4 for LoRA and 2e-5 for a full fine-tune, for a few epochs. Check validation loss each epoch and keep the best checkpoint.
- Small fine-tunes swing between seeds: run at least three.
- Keep a check set of what the base model did well, since fine-tuning can erase it.
- Distill when a large model labels well but costs too much per row: let it label, train a small model on those labels, and score the small model on the human gold set.
- Use one embedding model and version for training and serving. A new one means embedding everything again.
- Both machines are Apple Silicon. Use PyTorch on `mps`, or MLX (`python -m mlx_lm lora` for language models). Run one batch of any new library before you plan around it, since CUDA-only kernels fail here.

Done when the evaluation table shows each rung tried, and the save records the checkpoint name and revision hash, the prompt, the adapter weights and the label set.
