# Lab 04 – Fine Tuning an LLM Using LoRA - 17/10/2026

## GPU check

![GPU Information](screenshots/01_gpu_information.png)

## Dataset Preparation

- TechZone Computers (fictional computer shop).
- Training dataset: 35 question and answer pairs.
- Testing dataset: 10 unseen questions.

![Training Dataset](screenshots/02_training_dataset.png)

## Original Model Testing

Qwen2.5-0.5B-Instruct was selected because of its relatively small size and lower computational requirements. The original model was tested on 10 unseen questions before fine tuning.

![Original Model](screenshots/03_original_model.png)

## PEFT and LoRA Configuration

LoRA freezes the pretrained model weights and trains low rank weight updates instead of updating the entire model.

| Parameter | Value |
|---|---:|
| Rank | 8 |
| Alpha | 16 |
| Dropout | 0.05 |
| Target modules | q_proj, v_proj |
| Total parameters | 494,573,440 |
| Trainable parameters | 540,672 |
| Trainable percentage | 0.1093% |

Standard LoRA was used rather than QLoRA.

![LoRA Parameters](screenshots/04_lora_parameters.png)

## Supervised Fine Tuning

| Training configuration | Value |
|---|---:|
| Epochs | 10 |
| Batch size | 2 |
| Gradient accumulation | 4 |
| Learning rate | 0.0002 |
| Maximum sequence length | 256 |
| Optimizer | AdamW |
| Training runtime | 25.76 seconds |
| Average training loss | 2.2408 |

![Training Results](screenshots/05_training_results.png)

## Training Loss

The training loss was plotted to visualize the learning process. A generally decreasing loss indicates improved prediction of training tokens, but does not guarantee factual accuracy on unseen questions.

![Training Loss](screenshots/06_training_loss.png)

## Fine Tuned Model Testing

The fine tuned model was tested using the same 10 unseen questions.

![Fine-Tuned Model](screenshots/07_fine_tuned_model.png)

## Model Comparison

Both models were compared against reference answers. Fine tuning produced more concise responses in several cases, but some domain specific facts remained incorrect.

| Topic | Expected answer | Fine-tuned response assessment |
|---|---|---|
| Store location | Colombo | Incorrect: San Francisco |
| Delivery to Kandy | Available | Incorrect: denied delivery |
| Laptop RAM upgrade | Available for compatible laptops | Partially aligned: RAM upgrade possible |
| Delivery for Rs. 60,000 | Free | Incorrect: Rs. 1,500 charge |
| Online order collection | Available in Colombo | Correct |

![Model Comparison](screenshots/08_model_comparison.png)

## Evaluation

ROUGE-L F1 was used to measure text similarity between generated and reference answers.

| Model | Mean ROUGE-L F1 |
|---|---:|
| Original model | 0.108973 |
| Fine-tuned model | 0.178488 |

The ROUGE-L score improved by approximately 63.8% relative to the original model. However, improved textual similarity does not guarantee factual correctness. Manual numerical factual scoring was not performed.

![Evaluation](screenshots/09_evaluation.png)

## Model Saving and Interactive Testing

- Saved the trained LoRA adapter and tokenizer.
- Tested the fine tuned model through an interactive question and answer interface.

![Interactive Test](screenshots/10_interactive_test.png)

## Limitations and Conclusion

LoRA enabled fine tuning using only 0.1093% of the model parameters. Although ROUGE-L improved, the model continued to hallucinate shop specific information. The small training dataset and model capacity may limit performance. A larger and more diverse dataset and further factual evaluation could improve reliability.


