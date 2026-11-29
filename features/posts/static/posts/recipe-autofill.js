const form = document.querySelector("#gathering-form");
const defaults = JSON.parse(document.querySelector("#gathering-recipe-defaults").textContent);
const {
  recipe, meal_name, meal_description, meal_image,
  use_recipe_image, dietary_tags, may_contain_allergens,
} = form.elements;
const preview = document.querySelector("#recipe-photo-preview");

function updatePreview() {
  const image = defaults[recipe.value]?.image;
  preview.hidden = !image || !use_recipe_image.checked || meal_image.files.length > 0;
  if (preview.hidden) {
    preview.removeAttribute("src");
  } else {
    preview.src = image;
  }
}

recipe.addEventListener("change", () => {
  const selected = defaults[recipe.value];
  use_recipe_image.checked = Boolean(selected?.image);
  if (selected) {
    meal_name.value = selected.name;
    meal_description.value = selected.description;
    for (const option of dietary_tags.options) {
      option.selected = selected.dietary.includes(option.value);
    }
    may_contain_allergens.value = selected.allergens.join(", ");
    may_contain_allergens.dispatchEvent(new Event("change"));
    const clearPhoto = form.elements["meal_image-clear"];
    if (clearPhoto && selected.image) clearPhoto.checked = false;
  }
  updatePreview();
});

use_recipe_image.addEventListener("change", updatePreview);
meal_image.addEventListener("change", updatePreview);
updatePreview();
