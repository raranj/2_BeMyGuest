"""Synthetic benchmark inputs and expected outputs, defined before inference."""

# Slug, title, cuisine, description, location, dietary tags, declared allergens.
GATHERINGS = [
    ("stew", "Winter Soup Night", "French", "Slow-cooked beef and vegetable stew by the fireplace.", "Urbana", [], []),
    ("curry", "Coconut Lentil Supper", "Indian", "Red lentil and coconut curry with basmati rice.", "Urbana", ["vegan"], []),
    ("tacos", "Street Taco Tuesday", "Mexican", "Build your own chicken tacos with salsa and lime.", "Champaign", [], []),
    ("sushi", "Roll Your Own Sushi", "Japanese", "A hands-on salmon and avocado sushi workshop.", "Champaign", ["pescatarian"], ["fish"]),
    ("brunch", "Sunday Breakfast Club", "American", "Pancakes, scrambled eggs, and coffee late in the morning.", "Urbana", ["vegetarian"], ["milk", "egg", "wheat"]),
    ("pizza", "Backyard Pizza Party", "Italian", "Wood-fired margherita pizzas with mozzarella and basil.", "Champaign", ["vegetarian"], ["milk", "wheat"]),
    ("bbq", "Summer Cookout", "American", "Outdoor barbecue with grilled ribs and corn on the cob.", "Savoy", [], []),
    ("hummus", "Mezze on the Patio", "Lebanese", "Hummus, tahini, falafel, and shared small plates.", "Urbana", ["vegan"], ["sesame"]),
    ("cookies", "Holiday Cookie Swap", "American", "Trade sweet baked treats including peanut butter cookies.", "Savoy", ["vegetarian"], ["peanut", "egg", "wheat"]),
    ("noodles", "Cold Noodle Picnic", "Thai", "Chilled rice noodles with lime, peanuts, and herbs.", "Urbana", ["vegan"], ["peanut"]),
    ("tea", "Afternoon Tea and Shortbread", "British", "Black tea with lemon and buttery biscuits.", "Champaign", ["vegetarian"], ["milk", "wheat"]),
    ("tofu", "Korean Barbecue Night", "Korean", "Tabletop grilling with soy-marinated tofu and mushrooms.", "Champaign", ["vegan"], ["soy"]),
]

# Each query has its own acceptable first result set.
SEARCH_CASES = [
    ("A cozy evening with a bowl of hearty soup", {}, {"stew"}),
    ("Learn how to make Japanese rice rolls", {}, {"sushi"}),
    ("Outdoor dinner with meat straight from the grill", {}, {"bbq"}),
    ("Swap homemade baked sweets with neighbors", {}, {"cookies"}),
    ("Late morning meal with coffee and flapjacks", {}, {"brunch"}),
    ("Make your own Mexican street food with chicken", {}, {"tacos"}),
    ("Split a pie topped with basil and fresh cheese", {}, {"pizza"}),
    ("Tea and biscuits in Champaign", {"location": "Champaign"}, {"tea"}),
    ("A plant-based barbecue with mushrooms", {"dietary": "vegan"}, {"tofu"}),
    ("An Indian-style bowl with pulses and rice", {"dietary": "vegan", "location": "Urbana"}, {"curry"}),
    ("A picnic with chilled noodles", {"allergens_text": "sesame"}, {"noodles"}),
    ("Vegan picnic food with lime or shareable dips", {"dietary": "vegan", "allergens_text": "peanut"}, {"hummus"}),
]

# Expected labels follow the app's ingredient-only convention. Mixed diets
# (including the salmon-and-bacon case) use omnivore.
RECIPE_CASES = [
    (["2 zucchini", "olive oil", "garlic", "salt"], "vegan", set()),
    (["red lentils", "coconut milk", "cumin", "spinach"], "vegan", set()),
    (["chickpeas", "tahini", "lemon juice", "garlic"], "vegan", {"sesame"}),
    (["firm tofu", "rice vinegar", "ginger", "scallions"], "vegan", {"soy"}),
    (["2 eggs", "1 cup whole milk", "1 cup wheat flour"], "vegetarian", {"egg", "milk", "wheat"}),
    (["bananas", "wheat flour", "walnuts", "unsalted butter"], "vegetarian", {"wheat", "tree nuts", "milk"}),
    (["pumpkin", "2 eggs", "brown sugar", "vanilla extract"], "vegetarian", {"egg"}),
    (["ground beef", "roma tomatoes", "garlic", "salt"], "omnivore", set()),
    (["chicken breast", "peanut butter", "lime juice", "ginger"], "omnivore", {"peanut"}),
    (["salmon fillet", "bacon", "lemon", "black pepper"], "omnivore", {"fish"}),
    (["shrimp", "chicken breast", "wheat flour", "whole milk"], "omnivore", {"crustacean shellfish", "wheat", "milk"}),
    (["cashews", "almonds", "walnuts", "brown sugar"], "vegan", {"tree nuts"}),
]
