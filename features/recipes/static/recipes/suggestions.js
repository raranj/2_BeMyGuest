const suggestButton = document.querySelector("#recipe-suggest");
const recipeForm = suggestButton.form;
const ingredients = recipeForm.elements.ingredients_text;
const dietaryTag = recipeForm.elements.dietary_tag;
const allergens = recipeForm.elements.allergens_text;
const status = document.querySelector("#recipe-suggestion-status");
const evidence = document.querySelector("#recipe-allergen-evidence");
let ingredientRevision = 0;
let hasSuggestions = false;

suggestButton.hidden = false;

ingredients.addEventListener("input", () => {
  ingredientRevision += 1;
  if (hasSuggestions || suggestButton.disabled) {
    evidence.replaceChildren();
    evidence.hidden = true;
    status.textContent = "Ingredients changed. Review the dietary tag and allergens, or request new suggestions.";
  }
});

suggestButton.addEventListener("click", async () => {
  if (!ingredients.reportValidity()) return;

  const revision = ingredientRevision;
  const previousTag = dietaryTag.value;
  const previousAllergens = allergens.value;
  suggestButton.disabled = true;
  status.textContent = "Analyzing ingredients…";
  try {
    const response = await fetch(suggestButton.dataset.url, {
      method: "POST",
      headers: {"X-CSRFToken": recipeForm.elements.csrfmiddlewaretoken.value},
      body: new URLSearchParams({ingredients_text: ingredients.value}),
    });
    const suggestions = await response.json().catch(() => null);
    if (ingredientRevision !== revision) return;
    if (!response.ok || !suggestions) {
      status.textContent = suggestions?.error
        ?? "Suggestions could not be loaded. Refresh the page and sign in again if needed.";
      return;
    }
    if (dietaryTag.value !== previousTag || allergens.value !== previousAllergens) {
      status.textContent = "Your edits were kept. Request suggestions again to replace them.";
      return;
    }

    dietaryTag.value = suggestions.dietary_tag ?? "";
    allergens.value = suggestions.allergens.map(({name}) => name).join(", ");
    allergens.dispatchEvent(new Event("change"));
    evidence.replaceChildren(...suggestions.allergens.map(({name, ingredient}) => {
      const line = document.createElement("li");
      line.textContent = `${name} from ${ingredient}`;
      return line;
    }));
    evidence.hidden = suggestions.allergens.length === 0;
    hasSuggestions = true;
    status.textContent = suggestions.warning ?? (suggestions.allergens.length
      ? "Review the suggested dietary tag and allergens before publishing."
      : "No likely allergens were identified from the text. Check ingredient labels and preparation before publishing.");
  } catch {
    if (ingredientRevision === revision) {
      status.textContent = "Suggestions could not be loaded. You can complete the fields manually.";
    }
  } finally {
    suggestButton.disabled = false;
  }
});
