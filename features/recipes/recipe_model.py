from functools import lru_cache
from threading import Lock

from django.conf import settings


MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MODEL_REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"
inference_lock = Lock()


def model_directory():
    return settings.BASE_DIR / "data" / "recipe-model" / MODEL_REVISION


@lru_cache(maxsize=1)
def load_recipe_model():
    from transformers import AutoModelForCausalLM, AutoTokenizer

    directory = model_directory()
    if not (directory / "model.safetensors.index.json").is_file():
        raise FileNotFoundError("Recipe model is not prepared")
    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        directory, local_files_only=True, dtype="auto", use_safetensors=True,
    )
    return tokenizer, model


def generate_suggestion_text(messages):
    import torch

    with inference_lock, torch.inference_mode():
        tokenizer, model = load_recipe_model()
        prompt = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True,
        )
        inputs = tokenizer(prompt, return_tensors="pt")
        tokens = model.generate(
            **inputs, max_new_tokens=384, max_time=60, do_sample=False,
            temperature=None, top_p=None, top_k=None,
        )
        return tokenizer.decode(tokens[0, inputs.input_ids.shape[-1]:], skip_special_tokens=True)
