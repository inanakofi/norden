"""Build the browsable catalog from original home-kitchen adaptations."""

import json
from pathlib import Path


SOURCES = {
    "culture": ("Ghana National Commission on Culture · Regional food traditions", "https://ghanaculture.gov.gh/regional-representation-and-diversity/"),
    "research": ("Ghana Food Research Institute · Ghanaian staple foods and soups", "https://csirspace.foodresearchgh.org/bitstream/1/462/1/FRIRB_1_Whitby.pdf"),
    "maize": ("Ghana Food Research Institute · Maize in the Ghanaian diet", "https://csirspace.foodresearchgh.org/bitstream/1/207/1/HS_2_3_Dovlo.pdf"),
    "tom-brown": ("Baku Kitchen · Tom Brown", "https://bakukitchen.com/tom-brown/"),
    "north": ("Traditional Recipes from the Northern Region of Ghana", "https://nutritionconnect.org/sites/default/files/2021-02/eb0268_Traditional%20recipes%20from%20the%20Northern%20Region%20of%20Ghana.pdf"),
    "koko": ("Ghana Ministry of Tourism · Making of Koko", "https://www.motcca.gov.gh/en/wp-content/uploads/Making-of-Traditional-Food-called-Koko.pdf"),
    "volta": ("Ghana Ministry of Tourism · Akplijii, Aprapransa and Akpledze", "https://www.motac.gov.gh/en/wp-content/uploads/Traditional_Foods_Akplijii_Aprapransa_and_Akpledze.pdf"),
    "jollof": ("ETH Zürich NADEL cookbook · Jollof Rice, Ghana Style", "https://ethz.ch/content/dam/ethz/special-interest/gess/nadel-dam/teaching/MAS/MAS_NADEL_Cookbook_2025.pdf"),
    "beef-jollof": ("Nanaaba’s Kitchen · Beef jollof rice", "https://www.youtube.com/watch?v=vU9GPLL8uLo"),
    "light": ("Zoe Adjonyoh · Nkrakra chicken light soup", "https://apnews.com/article/6103b347906e85df99e32a93f604a1d3"),
    "green": ("Fran Osseo-Asare and Barbara Baëta · Green Abunabuna Soup with Snails", "https://app.ckbk.com/recipe/ghan13433c12s001r008/green-abunabuna-soup-with-snails"),
    "waakye": ("Zoe Adjonyoh · Waakye Rice", "https://www.nigella.com/recipes/guests/zoe-adjonyohs-waakye-rice"),
    "gino": ("Gino Ghana · Ghanaian home-cooking recipes", "https://www.gino.com.gh/recipes-list/"),
    "egg": ("Gabi Odebode · Ghanaian egg stew", "https://www.foodnetwork.com/recipes/food-network-kitchen/ghanaian-egg-stew-13351675"),
    "heritage": ("Ghana National Commission on Culture · Foundations of Ghanaian cuisine", "https://ghanaculture.gov.gh/cultural-and-historical-roots-of-ghanaian-cuisine/"),
    "italian": ("Barilla · Italian recipe collection", "https://www.barilla.com/it-it/ricette"),
    "carbonara": ("Barilla · Spaghetti alla carbonara", "https://www.barilla.com/it-it/ricette/tutte/spaghetti-alla-carbonara"),
    "japanese": ("Namiko Hirasawa Chen · Japanese weeknight meals", "https://www.justonecookbook.com/everyday/weeknight-dinner/"),
    "yakisoba": ("Namiko Hirasawa Chen · Chicken yakisoba", "https://www.justonecookbook.com/chicken-yakisoba/"),
    "dal": ("Swasthi’s Recipes · Chana dal", "https://www.indianhealthyrecipes.com/chana-dal-recipe/"),
    "biryani": ("Swasthi’s Recipes · Chicken biryani", "https://www.indianhealthyrecipes.com/chicken-biryani-recipe/"),
    "chana": ("Swasthi’s Recipes · Chana masala", "https://www.indianhealthyrecipes.com/chana-masala/"),
    "bibimbap": ("Maangchi · Bibimbap", "https://www.maangchi.com/recipe/bibimbap"),
    "pad-thai": ("Pailin Chongchitnant · Pad Thai", "https://hot-thai-kitchen.com/best-pad-thai/"),
    "green-curry": ("Pailin Chongchitnant · Thai green curry", "https://hot-thai-kitchen.com/green-curry-new-2/"),
    "egusi": ("Chef Lola’s Kitchen · Nigerian egusi soup", "https://cheflolaskitchen.com/egusi-soup-recipe/"),
    "nigerian-rice": ("Christopher Kimball’s Milk Street · Curried chicken fried rice", "https://apnews.com/article/0e1b2a080a938ae66bf68a60b6772f05"),
    "senegal": ("UNESCO · Ceebu jën, a culinary art of Senegal", "https://ich.unesco.org/en/RL/ceebu-jen-a-culinary-art-of-senegal-01748"),
    "shakshuka": ("Suzy Karadsheh · Shakshuka", "https://www.themediterraneandish.com/shakshuka-recipe/"),
    "hummus": ("Suzy Karadsheh · Hummus", "https://www.themediterraneandish.com/how-to-make-hummus/"),
    "guacamole": ("Rick Bayless · Simple guacamole for tacos", "https://www.rickbayless.com/recipe/simple-guacamole-for-tacos/"),
    "pancakes": ("King Arthur Baking · Buttermilk pancakes", "https://www.kingarthurbaking.com/recipes/buttermilk-pancakes-recipe"),
}

RECIPES = {}
PRODUCE = "Produce"
DAIRY = "Dairy & eggs"
MEAT = "Meat & fish"


def ingredients(lines):
    result = []
    for line in lines.splitlines():
        if line.strip():
            name, quantity, *aisle = (part.strip() for part in line.strip().split("|"))
            result.append({"name": name, "quantity": quantity, "aisle": aisle[0] if aisle else "Pantry"})
    return result


def recipe(key, name, family, minutes, items, method, *, servings=4, style="leaf", tags="", sources=(),
           origin="Ghana", collection="Ghanaian", prep=""):
    if key in RECIPES:
        raise ValueError(f"Duplicate recipe key: {key}")
    RECIPES[key] = {
        "key": key, "name": name, "family": family, "origin": origin, "collection": collection,
        "minutes": minutes, "servings": servings, "style": style, "tags": tags, "sources": list(sources),
        "ingredients": ingredients(items), "instructions": method, "prep": prep,
    }


def variant(base, key, name, extra, *, before="", after="", method="", omit=(), **changes):
    original = RECIPES[base]
    excluded = {name.casefold() for name in omit}
    additional = ingredients(extra)
    excluded.update(item["name"].casefold() for item in additional)
    items = [item for item in original["ingredients"] if item["name"].casefold() not in excluded] + additional
    recipe(
        key, name, changes.pop("family", original["family"]), changes.pop("minutes", original["minutes"]),
        "\n".join(f"{item['name']}|{item['quantity']}|{item['aisle']}" for item in items),
        "\n\n".join(filter(None, (before, method or original["instructions"], after))),
        **{**{key: original[key] for key in ("servings", "style", "tags", "sources", "origin", "collection", "prep")}, **changes},
    )


recipe("jollof-tomato", "Ghanaian tomato jollof rice", "Jollof rice", 55, """
    Long-grain rice|2 cups
    Tomatoes|4|Produce
    Onion|2|Produce
    Red bell pepper|1|Produce
    Ginger|1 thumb|Produce
    Garlic|3 cloves|Produce
    Scotch bonnet|1 or less|Produce
    Tomato paste|3 tbsp
    Vegetable stock|2 cups
    Vegetable oil|3 tbsp
    Bay leaf|1
    Dried thyme|1 tsp
""", "Blend tomatoes, one onion, pepper, ginger, garlic and Scotch bonnet. Fry the other onion and tomato paste, then reduce the blend in the pot until thick and the raw tomato taste disappears.\n\nStir in rinsed rice, thyme, bay leaf and enough stock to sit just above the rice. Cover tightly and cook on low until tender. Let it rest covered before fluffing.", style="clay", tags="jollof Ghana style party rice tomato rice", sources=("jollof", "heritage"), prep="Blend the pepper and tomato base and rinse the rice.")
variant("jollof-tomato", "jollof-chicken", "Ghanaian jollof with chicken", """
    Chicken thighs|700 g|Meat & fish
    Chicken stock|2 cups
""", omit=("Vegetable stock",), before="Season chicken with salt, grated ginger and thyme. Brown both sides and finish cooking it through. Reserve the cooking juices for the rice.", after="Serve the browned chicken beside the jollof, or nestle it on top to warm during the final few minutes.", minutes=75, tags="jollof rice with chicken protein")
variant("jollof-tomato", "jollof-beef", "Ghanaian jollof with beef", """
    Stewing beef|550 g|Meat & fish
    Beef stock|2 cups
""", omit=("Vegetable stock",), before="Simmer the seasoned beef until fork-tender, then brown drained pieces. Use their strained cooking liquid as some of the beef stock.", after="Fold in the tender beef before resting the rice.", minutes=105, sources=("jollof", "beef-jollof"))
variant("jollof-tomato", "jollof-goat", "Ghanaian jollof with goat", """
    Bone-in goat|700 g|Meat & fish
    Goat cooking stock|2 cups
""", omit=("Vegetable stock",), before="Simmer goat with ginger and a little onion until tender. Strain the cooking liquid for the rice and brown the meat separately.", after="Serve the goat over the finished jollof.", minutes=115)
variant("jollof-tomato", "jollof-fish", "Ghanaian jollof with fried fish", """
    Tilapia fillets|500 g|Meat & fish
    Lime|1|Produce
""", after="Season the fish with salt, ginger and a little lime. Pan-fry until it flakes and is cooked through. Serve alongside the tomato rice.", minutes=65)
variant("jollof-tomato", "jollof-vegetables", "Ghanaian vegetable jollof", """
    Carrot|2|Produce
    Green peas|1 cup|Frozen
    Green beans|150 g|Produce
""", after="Dice the carrots and green beans. Steam them until just tender and fold them and warmed peas into the resting rice.", tags="jollof vegetarian plant based")

recipe("fried-rice-vegetable", "Ghanaian vegetable fried rice", "Fried rice", 25, """
    Cooked long-grain rice|4 cups
    Carrot|2|Produce
    Spring onions|4|Produce
    Green beans|150 g|Produce
    Green peas|½ cup|Frozen
    Garlic|2 cloves|Produce
    Curry powder|1 tsp
    Light soy sauce|1 tbsp
    Vegetable oil|2 tbsp
""", "Dice the vegetables and separate the grains of chilled, properly stored rice. Stir-fry the carrots and beans over high heat, adding garlic, peas and spring onions near the end.\n\nAdd rice in batches with curry powder and soy sauce. Toss until the grains are loose and steaming hot.", style="sun", tags="fried rice Ghana style vegetables", sources=("gino",), prep="Dice the vegetables. Use chilled rice that was cooled promptly and refrigerated.")
variant("fried-rice-vegetable", "fried-rice-chicken", "Ghanaian chicken fried rice", "Chicken breast|350 g|Meat & fish", before="Dice and stir-fry the chicken until fully cooked. Take it out while you fry the vegetables, then return it with the rice.", minutes=35)
variant("fried-rice-vegetable", "fried-rice-beef", "Ghanaian beef fried rice", "Beef steak|350 g|Meat & fish", before="Slice beef thinly across the grain. Sear in batches, set aside and toss back through the hot rice before serving.", minutes=35)
variant("fried-rice-vegetable", "fried-rice-egg", "Ghanaian egg fried rice", "Eggs|3|Dairy & eggs", before="Scramble the eggs in the hot pan until set. Remove and break them into small pieces, then stir them back through at the end.")
variant("fried-rice-vegetable", "fried-rice-prawn", "Ghanaian prawn fried rice", "Prawns|350 g|Meat & fish", before="Stir-fry shelled prawns until opaque, then return them at the end to avoid overcooking.", minutes=30, tags="fried rice shrimp prawn Ghana")

recipe("light-chicken", "Light soup with chicken", "Light soup", 65, """
    Bone-in chicken|750 g|Meat & fish
    Tomatoes|4|Produce
    Onion|2|Produce
    Garden eggs|2|Produce
    Scotch bonnet|1 or less|Produce
    Ginger|1 thumb|Produce
    Garlic|3 cloves|Produce
    Thyme|2 sprigs|Produce
""", "Steam chicken gently with crushed ginger, garlic, thyme, onion and salt until it gives off its juices. Add water to cover and simmer with the whole tomatoes, garden eggs and pepper.\n\nLift out the softened vegetables, blend and strain them back into the pot. Simmer until chicken is cooked through and the broth tastes rounded. Serve with fufu or rice balls.", style="clay", sources=("research", "light"), tags="nkrakra nklakla fufuo pepper tomato broth", prep="Gather the peppers and aromatics. Portion the chicken.")
variant("light-chicken", "light-beef", "Light soup with beef", "Stewing beef|650 g|Meat & fish", omit=("Bone-in chicken",), method="Start the beef in a pot with onion, salt, ginger, garlic and thyme. Add water and simmer until almost fork-tender before adding the whole tomatoes, garden eggs and pepper. Blend the softened vegetables back into the broth and finish simmering until the beef is tender.", minutes=110)
variant("light-chicken", "light-goat", "Light soup with goat", "Bone-in goat|750 g|Meat & fish", omit=("Bone-in chicken",), method="Steam the goat with ginger, onion, garlic and thyme, add water, and simmer until nearly tender. Cook the tomatoes, garden eggs and pepper in the broth, then blend them back in. Finish with a gentle simmer and serve with fufu.", minutes=115)
variant("light-chicken", "light-fish", "Light soup with fresh tilapia", "Tilapia steaks|650 g|Meat & fish", omit=("Bone-in chicken",), method="Use water, onion, ginger, garlic and thyme to simmer whole tomatoes, garden eggs and pepper. Blend the soft vegetables into the broth. Slide in the fish and simmer gently without stirring hard until it flakes and cooks through.", minutes=45)

recipe("groundnut-chicken", "Groundnut soup with chicken", "Groundnut soup", 75, """
    Chicken pieces|750 g|Meat & fish
    Unsweetened peanut paste|¾ cup
    Tomatoes|4|Produce
    Onion|2|Produce
    Ginger|1 thumb|Produce
    Garlic|3 cloves|Produce
    Scotch bonnet|1 or less|Produce
""", "Steam seasoned chicken with onion, ginger and garlic, then add water and cook the tomatoes and pepper until soft. Blend and return those vegetables. Whisk smooth groundnut paste with a ladle of warm broth before adding it back.\n\nSimmer gently, stirring the bottom occasionally, until the groundnut taste is cooked out, the soup is glossy, and the chicken is cooked through. Serve with omo tuo.", style="sun", tags="groundnut peanut nkatenkwan nka tenkwan", sources=("research",), prep="Whisk the groundnut paste with a little warm water so it will stir in smoothly.")
variant("groundnut-chicken", "groundnut-beef", "Groundnut soup with beef", "Stewing beef|650 g|Meat & fish", omit=("Chicken pieces",), method="Simmer beef with onion, ginger and garlic until nearly tender. Cook the tomatoes and chilli in the same broth, blend and return them, then whisk peanut paste in with warm stock. Simmer slowly until the beef is tender and the soup is glossy.", minutes=110)
variant("groundnut-chicken", "groundnut-goat", "Groundnut soup with goat", "Goat pieces|750 g|Meat & fish", omit=("Chicken pieces",), method="Simmer goat with onion, ginger and garlic until it begins to soften. Blend cooked tomatoes and pepper into the broth. Thin the peanut paste with warm stock, stir it in, and gently finish cooking the meat.", minutes=115)
variant("groundnut-chicken", "groundnut-fish", "Groundnut soup with smoked fish", "Smoked mackerel|350 g|Meat & fish", omit=("Chicken pieces",), method="Cook the tomatoes, onion, ginger, garlic and pepper in water. Blend them back in, thin peanut paste with warm broth and simmer it in the pot. Pick bones from the fish and add it near the end to warm through.", minutes=50)
variant("groundnut-chicken", "groundnut-mushroom", "Groundnut soup with mushrooms", "Oyster mushrooms|400 g|Produce", omit=("Chicken pieces",), method="Brown sliced mushrooms in a little oil and set aside. Simmer and blend the tomatoes, onion, ginger, garlic and pepper. Whisk in thinned peanut paste, simmer until cooked, then return mushrooms for the last few minutes.", minutes=50, tags="peanut soup nkatenkwan vegetarian")

recipe("palm-fish", "Palm nut soup with smoked fish", "Palm nut soup", 60, """
    Unsweetened palm nut concentrate|500 g
    Smoked mackerel|350 g|Meat & fish
    Tomatoes|3|Produce
    Onion|2|Produce
    Ginger|1 thumb|Produce
    Scotch bonnet|1 or less|Produce
    Garden eggs|2|Produce
""", "Dilute the concentrate with water using the packet ratio, then simmer with onion, ginger, tomatoes, garden eggs and pepper. Blend the softened vegetables and return them to the pot.\n\nSimmer until the soup loses its raw palm taste and oil rises. Pick the fish for bones and add it near the end. Serve with fufu, rice balls or kokonte.", style="clay", tags="abenkwan palm soup palmnut banga", sources=("research", "volta"))
variant("palm-fish", "palm-beef", "Palm nut soup with beef", "Stewing beef|650 g|Meat & fish", omit=("Smoked mackerel",), method="Simmer the beef with onion and ginger until nearly tender. Add diluted palm concentrate, tomatoes, garden eggs and pepper. Purée the vegetables into the pot once soft and simmer until the beef is tender and palm oil rises.", minutes=110)
variant("palm-fish", "palm-goat", "Palm nut soup with goat", "Goat pieces|750 g|Meat & fish", omit=("Smoked mackerel",), method="Start goat with ginger and onion and simmer until nearly tender. Add diluted palm nut concentrate and cook tomatoes, garden eggs and pepper in it. Blend them back in and simmer gently until the meat is tender and the palm base is cooked.", minutes=120)
variant("palm-fish", "palm-chicken", "Palm nut soup with chicken", "Chicken pieces|750 g|Meat & fish", omit=("Smoked mackerel",), method="Steam seasoned chicken with onion and ginger, then add diluted palm concentrate, tomatoes, garden eggs and pepper. Blend the soft vegetables and return them to the base. Simmer until the palm base is cooked and the chicken is cooked through.", minutes=85)

recipe("kontomire-egg", "Kontomire stew with egg and agushie", "Kontomire stew", 45, """
    Kontomire leaves|500 g|Produce
    Ground agushie|½ cup
    Eggs|3|Dairy & eggs
    Tomatoes|4|Produce
    Onion|2|Produce
    Hot pepper|1|Produce
    Red palm oil|3 tbsp
""", "Remove tough stems and boil the cocoyam leaves well until soft, then drain and chop. Fry onion and pepper in palm oil, add crushed tomatoes and cook to a thick sauce.\n\nStir the agushie into a wet paste and let small spoonfuls set in the sauce before stirring. Add the leaves, then crack in beaten eggs and let the curds set. Serve with boiled yam or plantain.", tags="nkontomire palava palaver cocoyam egusi agushie ampesi", sources=("research", "culture"), prep="Wash and destem the kontomire. Grind the agushie if using whole seeds.")
variant("kontomire-egg", "kontomire-fish", "Kontomire stew with smoked fish", "Smoked mackerel|300 g|Meat & fish", omit=("Eggs",), method="Boil washed, destemmed cocoyam leaves well, drain and chop. Fry onion, tomatoes and pepper in palm oil. Drop in small amounts of moistened agushie and let them set. Fold in cooked leaves and deboned smoked fish, then simmer gently.", minutes=50)
variant("kontomire-egg", "kontomire-mushroom", "Kontomire stew with mushrooms", "Oyster mushrooms|300 g|Produce", omit=("Eggs",), method="Boil and chop the destemmed leaves. Brown mushrooms and set aside. Cook onion, tomatoes and pepper into a thick palm oil base, add small clumps of wet agushie and let them set. Fold in the mushrooms and leaves.", tags="nkontomire kontomire vegetarian palava")

recipe("abunabunu-snail", "Abunabunu with snails and smoked fish", "Abunabunu", 80, """
    Kontomire leaves|500 g|Produce
    Cleaned edible snails|400 g|Meat & fish
    Smoked fish|200 g|Meat & fish
    Garden eggs|2|Produce
    Tomatoes|2|Produce
    Onion|2|Produce
    Ginger|1 thumb|Produce
    Scotch bonnet|1 or less|Produce
""", "Start cleaned snails with onion, ginger and water and simmer until fully cooked and tender. Meanwhile boil the washed, destemmed kontomire and the garden eggs until soft. Blend them smooth.\n\nCook tomatoes and pepper into the snail broth, add the green purée and deboned smoked fish, and simmer gently. Serve with fufu.", tags="abunuabunu abunabuna abubu abunu nkwan green green Bono soup", sources=("green", "culture"), prep="Buy cleaned edible snails from a trusted seller. Sort and wash the leaves.")
variant("abunabunu-snail", "abunabunu-goat", "Abunabunu with goat and smoked fish", "Goat pieces|650 g|Meat & fish", omit=("Cleaned edible snails",), method="Simmer seasoned goat until tender. Boil the washed cocoyam leaves and garden eggs until soft, blend them and add to the tomato, onion and pepper broth. Finish with picked smoked fish and the goat.", minutes=110)
variant("abunabunu-snail", "abunabunu-mushroom", "Abunabunu with mushrooms", "Oyster mushrooms|400 g|Produce", omit=("Cleaned edible snails", "Smoked fish"), method="Boil the destemmed cocoyam leaves and garden eggs until soft, then blend. Brown mushrooms, simmer the tomato, onion, ginger and pepper together, then add the leaves and mushrooms and finish gently.", minutes=55, tags="abubu abunu nkwan abunabunu mushroom vegetarian green green")

recipe("gari-beans", "Gari and beans (gɔbɛ)", "Gari and beans", 80, """
    Dried black-eyed peas|2 cups
    Gari|1 cup
    Red palm oil|3 tbsp
    Onion|1|Produce
    Tomatoes|3|Produce
    Hot pepper|1|Produce
""", "Cook soaked black-eyed peas in fresh water until soft. Fry onion, tomato and pepper in palm oil and stir into the beans, adding a little bean liquid as needed.\n\nSprinkle gari over each serving just before eating. Offer sliced onion and extra pepper separately if you like.", style="sun", tags="gari beans gari and beans gob3 gobe yorke black eyed peas", sources=("research", "heritage"), prep="Soak the black-eyed peas ahead, or use pre-cooked peas to shorten the cook.")
variant("gari-beans", "red-red", "Red red with fried plantain", "Ripe plantains|3|Produce\nFrying oil|as needed", omit=("Gari",), method="Cook soaked peas until tender. Fry onion, pepper and tomatoes in red palm oil until well reduced. Fold in the beans and some bean liquid and simmer into a thick stew. Slice ripe plantains and fry until golden, then serve beside the stew.", tags="red red beans fried ripe plantain", minutes=85)
variant("gari-beans", "gari-beans-fish", "Gari and beans with smoked fish", "Smoked fish|220 g|Meat & fish", after="Pick the smoked fish for bones and fold it into the beans during their final simmer.", minutes=85)

recipe("kelewele", "Kelewele", "Fried plantain", 30, """
    Ripe plantains|3|Produce
    Ginger|1 thumb|Produce
    Scotch bonnet|½ or to taste|Produce
    Ground cloves|a pinch
    Frying oil|as needed
""", "Cut peeled plantains into bite-size pieces. Pound ginger, pepper, cloves and a little salt into a paste. Coat the pieces, then fry in small batches until golden, turning as needed. Drain and serve warm.", style="sun", tags="spiced fried ripe plantain snack", sources=("waakye", "heritage"))
recipe("fried-plantain", "Plain fried ripe plantain", "Fried plantain", 20, "Ripe plantains|3|Produce\nFrying oil|as needed", "Slice ripe, firm plantains on the diagonal. Fry in a shallow layer of hot oil until golden on both sides, then drain and lightly salt. Serve beside beans or waakye.", style="sun", tags="fried plantain red red", sources=("waakye", "research"))
recipe("fried-yam", "Fried yam with pepper", "Fried yam", 35, "White yam|700 g|Produce\nFrying oil|as needed\nHot pepper|1|Produce\nTomatoes|2|Produce\nOnion|½|Produce", "Peel and cut yam into sticks. Parboil in salted water until starting to soften, then drain and dry well. Fry until golden and cooked through. Crush the fresh pepper with tomato and onion for a side sauce.", style="sun", tags="fried yam chips kosua pepper snack", sources=("research",))

recipe("tomato-stew", "Ghanaian tomato stew", "Tomato stew", 45, """
    Tomatoes|6|Produce
    Onion|2|Produce
    Ginger|1 thumb|Produce
    Garlic|3 cloves|Produce
    Hot pepper|1 or less|Produce
    Tomato paste|2 tbsp
    Vegetable oil|3 tbsp
    Dried thyme|½ tsp
""", "Blend tomatoes with one onion, ginger, garlic and pepper. Fry the sliced second onion and tomato paste, then add the blend and thyme. Simmer uncovered, stirring as it thickens, until the sauce is rich and the raw tomato taste has cooked out.", style="clay", tags="tomatoe stew red stew Ghana chalé", sources=("gino", "light"), prep="Blend the tomatoes and aromatics.")
variant("tomato-stew", "tomato-stew-chicken", "Ghanaian chicken tomato stew", "Chicken pieces|700 g|Meat & fish", before="Season and brown the chicken. Add it with its juices when the tomato sauce starts to thicken, then simmer until cooked through.", minutes=75)
variant("tomato-stew", "tomato-stew-beef", "Ghanaian beef tomato stew", "Stewing beef|600 g|Meat & fish", before="Simmer seasoned beef in water until tender. Brown the drained meat and reserve a little stock.", after="Simmer the beef and a splash of its stock in the thickened tomato sauce for the last 10 minutes.", minutes=105)
variant("tomato-stew", "tomato-stew-fish", "Ghanaian tomato stew with fried fish", "Tilapia steaks|550 g|Meat & fish", before="Season and pan-fry the tilapia until cooked through.", after="Nestle the fried fish into the thick sauce just before serving.", minutes=60)
variant("tomato-stew", "tomato-stew-sardine", "Ghanaian sardine tomato stew", "Tinned sardines|2 tins|Meat & fish", after="Gently fold drained sardines into the reduced tomato base and warm through.", minutes=40)
variant("tomato-stew", "egg-stew-boiled", "Ghanaian egg stew with boiled eggs", "Eggs|6|Dairy & eggs", after="Hard-boil and peel the eggs. Score them lightly and let them warm in the tomato stew for 5 to 10 minutes.", family="Egg stew", tags="egg stew boiled eggs tomato kenkey yam", sources=("egg", "gino"))
variant("tomato-stew", "egg-stew-curds", "Ghanaian egg stew with soft curds", "Eggs|5|Dairy & eggs", after="Beat the eggs and pour them into the thick sauce over gentle heat. Let them start to set, then fold in broad strokes until cooked through. Serve with yam or plantain.", family="Egg stew", tags="egg stew scrambled eggs ampesi", sources=("egg", "gino"))

recipe("spaghetti-ghana", "Ghanaian tomato spaghetti", "Ghanaian spaghetti", 35, """
    Spaghetti|350 g
    Tomatoes|4|Produce
    Onion|1|Produce
    Garlic|2 cloves|Produce
    Hot pepper|to taste|Produce
    Tomato paste|2 tbsp
    Carrot|1|Produce
    Vegetable oil|2 tbsp
""", "Cook spaghetti until just tender. Fry sliced onion, garlic, pepper and tomato paste, add blended tomato and diced carrot, and reduce to a thick stew. Toss in the drained spaghetti with a splash of pasta water.", style="clay", tags="spagheti Ghana spaghetti stir fry", sources=("gino",))
variant("spaghetti-ghana", "spaghetti-sardine", "Ghanaian spaghetti with sardines and egg", "Tinned sardines|2 tins|Meat & fish\nEggs|3|Dairy & eggs", after="Fold drained sardines through the tomato spaghetti. Serve with firm boiled or fried eggs.", minutes=40)
variant("spaghetti-ghana", "spaghetti-chicken", "Ghanaian chicken spaghetti stir-fry", "Chicken breast|350 g|Meat & fish\nBell pepper|1|Produce", before="Stir-fry bite-size chicken and pepper until chicken is cooked through, then set aside.", after="Fold the chicken and peppers into the sauced spaghetti.", minutes=45)
recipe("indomie-egg", "Ghanaian-style Indomie with egg", "Instant noodles", 20, "Instant noodles|2 packs\nEggs|2|Dairy & eggs\nOnion|½|Produce\nCarrot|1|Produce\nSpring onions|2|Produce\nHot pepper|to taste|Produce\nVegetable oil|1 tbsp", "Soften noodles in hot water and drain while just firm. Fry sliced vegetables and pepper, scramble in the eggs until set, then toss everything with the noodles and some of the packet seasoning. Finish with sliced spring onion.", style="sun", servings=2, tags="indomie instant noodle stir fry Ghanaian home-style", sources=("gino",))
variant("indomie-egg", "indomie-chicken", "Ghanaian-style Indomie with chicken", "Chicken breast|250 g|Meat & fish", omit=("Eggs",), method="Cook and drain the noodles. Stir-fry small chicken pieces until cooked, then add sliced onion, carrot, pepper and spring onions. Toss the noodles into the pan with a little packet seasoning and serve hot.", minutes=25)
variant("indomie-egg", "indomie-vegetable", "Ghanaian-style vegetable Indomie", "Cabbage|1 cup|Produce\nBell pepper|1|Produce", omit=("Eggs",), method="Drain the cooked noodles. Stir-fry shredded cabbage, peppers, onion and carrot, season with pepper and some packet seasoning, then toss with the noodles until evenly hot.", tags="indomie vegetarian if seasoning chicken-free instant noodles")

recipe("garden-egg-stew", "Ghanaian garden egg stew", "Vegetable stew", 45, "Garden eggs|650 g|Produce\nTomatoes|3|Produce\nOnion|2|Produce\nHot pepper|1|Produce\nRed palm oil|3 tbsp", "Boil garden eggs until completely soft, then crush coarsely. Fry onion and pepper in palm oil, add crushed tomatoes and cook down. Stir in the garden eggs and simmer. Serve with ampesi.", sources=("research", "culture"), tags="garden egg aubergine vegetarian stew ampesie")
variant("garden-egg-stew", "garden-egg-fish", "Garden egg stew with smoked fish", "Smoked mackerel|300 g|Meat & fish", after="Pick out the bones and add the smoked fish toward the end.", minutes=50)
recipe("cabbage-stew", "Ghanaian cabbage and carrot stew", "Vegetable stew", 35, "Cabbage|400 g|Produce\nCarrots|2|Produce\nTomatoes|4|Produce\nOnion|1|Produce\nGinger|1 tsp|Produce\nHot pepper|to taste|Produce\nVegetable oil|2 tbsp", "Cook onion, ginger and pepper in oil. Add blended tomato and reduce until thick. Stir in sliced cabbage and carrot with a splash of water. Cover briefly, then uncover once vegetables are tender and let the sauce tighten.", tags="vegetable stew Ghana cabbage vegetarian", sources=("gino",))
recipe("abom", "Kontomire abom with smoked fish", "Abom", 40, "Kontomire leaves|400 g|Produce\nSmoked fish|200 g|Meat & fish\nOnion|1|Produce\nHot pepper|1|Produce\nRed palm oil|2 tbsp", "Boil the washed cocoyam leaves until very tender. In an asanka or mortar, crush onion and pepper, then add the drained cooked leaves and mash coarsely. Fold in picked smoked fish and a little warmed palm oil. Serve with boiled plantain.", tags="abomu mashed kontomire ampesi palava Ghana", sources=("research", "culture"))

recipe("ampesi-yam", "Yam ampesi", "Ampesi", 30, "White yam|800 g|Produce\nSalt|to taste", "Peel and slice yam into large pieces. Cover with water and simmer with a little salt until a fork slips through. Drain and serve hot with a saved stew such as kontomire, garden egg or egg stew.", style="sun", tags="ampesi ampesie ampese boiled yam side", sources=("culture", "research"))
variant("ampesi-yam", "ampesi-plantain", "Plantain ampesi", "Green or just-ripe plantains|4|Produce", omit=("White yam",), method="Peel and cut plantains into thick lengths. Simmer in lightly salted water until tender, about 15 to 25 minutes depending on ripeness. Serve with kontomire stew or abom.", minutes=30)
variant("ampesi-yam", "ampesi-cocoyam", "Cocoyam ampesi", "Cocoyam corms|750 g|Produce", omit=("White yam",), method="Peel and halve the cocoyam. Boil in salted water until very tender all the way through. Drain and serve with garden egg stew.", minutes=35)
variant("ampesi-yam", "ampesi-cassava", "Cassava ampesi", "Food-grade sweet cassava|800 g|Produce", omit=("White yam",), method="Use ready-to-cook sweet cassava from a food seller. Follow the package preparation instructions, cook it thoroughly, and discard the cooking water. Remove the tough core and serve with a Ghanaian stew.", minutes=40)

recipe("tz-maize", "Tuo zaafi", "Tuo zaafi", 45, "Fine maize flour|2 cups\nCassava flour|½ cup\nWater|about 5 cups", "Whisk a little maize flour into cold water to make a thin slurry. Bring the rest of the water to a simmer, stir in the slurry and save a ladleful of the soft porridge. Mix in the remaining flours gradually, stirring firmly until the dough pulls away from the pot. Loosen with some of the reserved porridge if needed. Shape portions and serve with ayoyo and stew.", style="sun", tags="TZ tuo zafi northern Ghana maize swallow", sources=("north", "culture", "maize"))
variant("tz-maize", "tz-millet", "Millet tuo zaafi", "Fine millet flour|2 cups", omit=("Fine maize flour",), method="Cook a thin millet slurry into porridge. Reserve a little liquid, then stir in the rest of the millet flour and cassava flour. Beat out lumps over low heat until smooth and firm. Serve with ayoyo soup.", minutes=45, tags="TZ northern Ghana millet")
recipe("ayoyo", "Ayoyo soup for tuo zaafi", "Tuo zaafi", 25, "Ayoyo leaves (jute mallow)|350 g|Produce\nOnion|½|Produce\nDawadawa|1 tsp\nHot pepper|to taste|Produce\nWater|3 cups", "Finely chop the washed leaves. Simmer water, onion, dawadawa and pepper for a few minutes, then add the leaves and whisk as they soften. Cook until glossy and serve with tuo zaafi and a separate stew.", tags="ayoyo ayoyo soup TZ jute mallow northern Ghana dawadawa", sources=("north", "culture"))
recipe("akple", "Akple", "Akple", 35, "Fine maize flour|2 cups\nCassava flour|⅓ cup\nWater|about 4 cups", "Whisk part of the maize flour into cool water and cook it to a light porridge. Gradually beat in the remaining flour and cassava flour over gentle heat. Stir firmly until smooth and cooked, then scoop into balls with a damp bowl. Serve with okro soup.", style="sun", tags="akpele akple Volta Ewe akple okro", sources=("culture", "maize"))
recipe("okro-fish", "Ghanaian okro soup with smoked fish", "Okro soup", 45, "Okra|500 g|Produce\nSmoked fish|300 g|Meat & fish\nTomatoes|3|Produce\nOnion|2|Produce\nHot pepper|1|Produce\nRed palm oil|2 tbsp", "Fry onion and tomatoes with pepper in palm oil. Add water and the deboned smoked fish and simmer until the broth is seasoned. Stir chopped okra into the broth near the end and simmer until tender and glossy. Serve with banku or akple.", sources=("research", "culture"), tags="okro okra fetri detsi soup akple banku")
variant("okro-fish", "okro-seafood", "Ghanaian okro soup with fish and prawns", "Prawns|250 g|Meat & fish", after="Stir in peeled prawns with the okra and simmer just until the prawns turn opaque and cook through.", minutes=50)
variant("okro-fish", "okro-beef", "Ghanaian okro soup with beef", "Stewing beef|600 g|Meat & fish", omit=("Smoked fish",), method="Simmer beef with onion and salt until tender. Make a tomato and pepper base with the remaining onion and palm oil. Add beef and some of its stock, then finish with chopped okra.", minutes=105)
recipe("fufu-plantain", "Plantain and cassava fufu", "Fufu", 50, "Food-grade sweet cassava|500 g|Produce\nGreen plantains|4|Produce", "Use ready-to-cook sweet cassava and prepare it according to the package. Cook cassava and peeled plantain separately until very tender, and drain. Pound the cooked plantain and cassava until smooth and stretchy. Shape with damp hands and serve with light soup or abunabunu.", style="sun", tags="fufuo pounded fufu cassava plantain Ghana", sources=("research", "heritage"))
variant("fufu-plantain", "fufu-flour", "Fufu from plantain and cassava flour", "Plantain-cassava fufu flour|2 cups\nWater|package amount", omit=("Food-grade sweet cassava", "Green plantains"), method="Mix the fufu flour and water according to the packet. Heat and stir until the dough thickens and pulls from the pan. Cook for the full packet time, then shape and serve with soup.", minutes=20, tags="fufuo instant flour fufu quick")
recipe("koko-millet", "Hausa koko", "Koko", 20, "Fermented millet koko flour|1 cup\nWater|4 cups\nGinger|1 tsp|Produce\nGround cloves|a pinch\nSugar|to taste", "Stir fermented millet flour into some cool water until lump-free. Bring the remaining water to a boil with ginger and cloves. Whisk in the millet mixture and simmer until it thickens and tastes cooked. Sweeten to taste and serve with koose.", style="sun", tags="hausa kooko millet porridge fermented breakfast", sources=("koko", "north", "maize"))
recipe("koko-corn", "Corn dough koko (akasa)", "Koko", 20, "Fermented maize dough|½ cup\nWater|4 cups\nSugar|to taste\nMilk|optional|Dairy & eggs", "Loosen the maize dough in cold water and sieve out coarse bits. Whisk into the simmering water, stirring until smooth and cooked. Thin as needed and serve with sugar or milk to taste.", style="sun", tags="kooko koko akasa akatsa corn dough Ga Ewe porridge", sources=("koko", "maize"))
recipe("tom-brown", "Tom Brown porridge", "Tom Brown", 15, "Roasted Tom Brown cereal flour|½ cup\nWater|2½ cups\nMilk|optional|Dairy & eggs\nSugar|to taste", "Mix the roasted cereal flour with a little cold water. Whisk into simmering water and cook gently, stirring, until thick and smooth. Thin with water or milk and sweeten to taste. Check the mix label for soy or groundnuts.", style="sun", servings=2, tags="tom rown tombrown roasted maize soy breakfast Ghana porridge", sources=("tom-brown", "maize"))

recipe("waakye", "Waakye", "Waakye", 85, "Dried black-eyed peas|1 cup\nLong-grain rice|2 cups\nWaakye leaves|1 small bundle\nWater|as needed", "Cook soaked beans and the washed sorghum leaves in fresh water until the beans are nearly tender. Add rinsed rice and enough liquid to cook it. Cover and cook until the rice and beans are soft. Remove the leaves and serve with shito, stew or egg.", style="sun", tags="waakye rice and beans sorghum leaf breakfast Ghana", sources=("waakye", "north"), prep="Soak dried beans ahead and rinse the waakye leaves.")
variant("waakye", "waakye-plate", "Waakye plate with egg, gari and shito", "Eggs|4|Dairy & eggs\nGari|½ cup\nShito|to taste\nSpaghetti|150 g", after="Cook the spaghetti and hard-boil the eggs. Plate the waakye with them and a spoon of gari and shito.", minutes=95)
recipe("banku", "Banku", "Banku", 35, "Fermented maize dough|2 cups\nPrepared cassava dough|1 cup\nWater|about 2 cups\nSalt|to taste", "Blend both doughs with water until smooth. Cook over medium-low heat, stirring continuously with a sturdy spoon. Beat the thickening dough until cohesive, smooth and fully cooked. Portion with a damp bowl.", style="sun", tags="banku fermented corn maize cassava Ga Ghana staple", sources=("research", "maize", "culture"))
recipe("banku-tilapia", "Banku with grilled tilapia", "Banku", 65, "Prepared banku|4 portions\nCleaned whole tilapia|2|Meat & fish\nLime|1|Produce\nGinger|1 thumb|Produce\nGarlic|3 cloves|Produce\nHot pepper|to taste|Produce\nTomato|2|Produce\nOnion|1|Produce", "Score the tilapia and rub with ginger, garlic, salt and lime. Grill until the flesh flakes and is cooked to the bone. Crush tomato, onion and pepper for a side sauce. Warm banku and serve together.", tags="banku tilapia grille Ghana pepper Ga", sources=("culture", "research"))
recipe("kenkey-fish", "Ga kenkey with fried fish", "Kenkey", 35, "Prepared Ga kenkey|4 portions\nFish steaks|550 g|Meat & fish\nTomatoes|2|Produce\nOnion|1|Produce\nHot pepper|to taste|Produce\nFrying oil|as needed", "Season and fry the fish until cooked through. Steam or reheat the wrapped kenkey according to its package instructions. Crush tomato, onion, pepper and salt together, then serve with the kenkey and fish.", tags="komi kenkey Ga fermented maize pepper fish", sources=("culture", "maize", "heritage"))
variant("kenkey-fish", "fante-kenkey-fish", "Fante kenkey with smoked fish and pepper", "Prepared Fante kenkey|4 portions\nSmoked fish|350 g|Meat & fish", omit=("Prepared Ga kenkey", "Fish steaks", "Frying oil"), method="Warm the wrapped Fante kenkey and flake the warmed smoked fish, removing bones. Crush tomatoes, onion and pepper and serve on the side.", minutes=25, tags="Fante kenkey dokono Central Region smoked fish")
recipe("omo-tuo", "Omo tuo (Ghanaian rice balls)", "Omo tuo", 45, "Rice|2 cups\nWater|about 4½ cups\nSalt|to taste", "Cook rinsed rice with extra water until unusually soft. Mash it while hot, then shape it into balls using a damp bowl or spoon. Serve with groundnut soup or palm nut soup.", style="sun", tags="omotuo omo tuo rice balls soup Sunday", sources=("research",))
recipe("angwa-mo", "Angwa mo (Ghanaian oil rice)", "Angwa mo", 35, "Long-grain rice|2 cups\nOnion|2|Produce\nVegetable oil|3 tbsp\nWater|about 3 cups\nSalt|to taste", "Fry thinly sliced onion in oil until deeply golden. Add rinsed rice and stir to coat, then add water and salt. Cover and cook gently until the rice is tender. Serve with pepper sauce or an egg.", style="sun", tags="angwa moo oil rice angwamo Ghana braised rice", sources=("research", "gino"))
variant("angwa-mo", "angwa-mo-koobi", "Angwa mo with koobi and egg", "Koobi (salted tilapia)|100 g|Meat & fish\nEggs|4|Dairy & eggs", before="Rinse the koobi and soak briefly if very salty. Sauté small pieces with the onions, then cook with the rice and use less salt.", after="Serve with cooked fried eggs.", minutes=40, tags="angwa mo koobi salted tilapia Ghana oil rice")
recipe("mpotompoto-yam", "Mpotompoto yam pottage", "Mpotompoto", 50, "White yam|800 g|Produce\nSmoked fish|200 g|Meat & fish\nOnion|1|Produce\nTomatoes|2|Produce\nHot pepper|1|Produce\nRed palm oil|3 tbsp", "Simmer diced yam with onion, tomato and pepper until beginning to break down. Lightly mash some pieces to thicken the liquid, then add palm oil and picked smoked fish. Simmer until the remaining yam is tender.", style="clay", tags="mpoto mpoto nyoma yam porridge Akan Ghana", sources=("research", "heritage"))
variant("mpotompoto-yam", "mpotompoto-cocoyam", "Mpotompoto with cocoyam", "Cocoyam corms|800 g|Produce", omit=("White yam",), method="Simmer peeled diced cocoyam with tomato, pepper and onion until thoroughly soft. Crush some pieces in the broth, then stir in palm oil and deboned fish. Finish at a gentle simmer.", minutes=55)
recipe("eto-plantain", "Plantain ɛto with eggs and groundnuts", "Ɛto", 40, "Ripe plantains|4|Produce\nRed palm oil|3 tbsp\nOnion|1|Produce\nHot pepper|½|Produce\nRoasted groundnuts|¼ cup\nEggs|4|Dairy & eggs", "Boil the plantains until soft and hard-boil the eggs. Crush onion and pepper in an asanka, add drained plantain and mash. Stir through warmed palm oil and finish with groundnuts and halved eggs.", style="sun", tags="eto otor etɔ Akan mashed plantain ceremony", sources=("heritage", "research"))
variant("eto-plantain", "eto-yam", "Yam ɛto", "White yam|750 g|Produce", omit=("Ripe plantains",), method="Boil peeled yam until tender and hard-boil the eggs. Mash the drained yam with pounded onion and pepper, work in warmed palm oil, and serve with groundnuts and eggs.", tags="eto etɔ yam Akan Ghana")
recipe("aprapransa", "Aprapransa with crab", "Aprapransa", 55, "Roasted maize meal|2 cups\nPalm nut soup|4 cups\nCleaned crabs|4|Meat & fish\nCooked black-eyed peas|1 cup\nOnion|1|Produce", "Cook cleaned crabs in simmering palm nut soup until fully cooked. Remove them and whisk roasted maize meal into the soup a little at a time until thick. Stir in cooked peas and serve with crab on top.", style="clay", tags="aprapransa akplijii roasted corn palm nut crab Ga Volta", sources=("volta", "heritage"))
recipe("abolo", "Steamed abolo", "Abolo", 70, "Ready fermented maize dough|350 g\nMaize flour|½ cup\nSugar|2 tbsp\nBanana leaves or parchment|for wrapping\nWater|as needed", "Loosen the maize dough with water, stir in sugar and enough maize flour to make a thick batter, and spoon into lined heatproof cups or leaf parcels. Steam until firm all the way through. Serve with pepper and small fish if desired.", style="sun", tags="abolo ablo Ewe Volta steamed maize", sources=("maize", "culture"))
recipe("kokonte", "Kokonte", "Kokonte", 25, "Food-grade kokonte flour|2 cups\nWater|about 4 cups", "Prepare the dried cassava flour according to the pack. Stir gradually into simmering water and beat until smooth and firm, then cook through as directed. Serve with palm nut or groundnut soup.", style="sun", tags="kokonte konkonte lapiwa dried cassava swallow", sources=("research",))
recipe("koose", "Koose (Ghanaian bean fritters)", "Koose", 55, "Peeled black-eyed peas|2 cups soaked\nOnion|½|Produce\nHot pepper|1 or less|Produce\nFrying oil|as needed", "Blend soaked, peeled peas with onion and pepper using very little water. Whip the batter with a spoon to aerate, season it, then fry spoonfuls in small batches until golden and fully cooked through. Serve with Hausa koko.", style="sun", tags="koose akara kosai bean fritters breakfast", sources=("north", "research"), prep="Soak and peel the beans if starting from whole dried peas.")
recipe("tubaani", "Tubaani (steamed bean pudding)", "Tubaani", 65, "Black-eyed pea flour|2 cups\nWater|as needed\nOnion|1|Produce\nHot pepper|to taste|Produce\nVegetable oil|2 tbsp", "Beat pea flour and water into a thick batter with a little salt. Portion into lined ramekins or leaf wrappers. Steam until set all the way through, then serve with onion and pepper fried in oil.", style="sun", tags="tubani tubaani Northern Ghana steamed cowpea", sources=("north",))
recipe("bofrot", "Bofrot", "Bofrot", 105, "All-purpose flour|2½ cups\nInstant yeast|2 tsp\nSugar|¼ cup\nWarm water|about 1 cup\nNutmeg|¼ tsp\nFrying oil|as needed", "Mix flour, yeast, sugar, salt and nutmeg, then beat in warm water to form a thick sticky batter. Cover and let it rise until airy. Fry small portions in batches until deep golden and cooked through; drain before serving.", style="sun", tags="boflot bofrot puff puff Ghana doughnut", sources=("heritage",))
recipe("shito", "Ghanaian black shito", "Shito", 70, "Dried shrimp powder|½ cup|Meat & fish\nSmoked fish powder|¼ cup|Meat & fish\nOnion|2|Produce\nGinger|1 thumb|Produce\nGarlic|4 cloves|Produce\nDried chilli flakes|2 tbsp\nTomato paste|2 tbsp\nVegetable oil|¾ cup", "Blend onion, ginger and garlic. Cook the blend slowly in oil to drive off moisture, then stir in paste, chilli and the fish powders. Simmer and stir until very thick and dark. Cool and refrigerate in a clean covered container.", style="clay", tags="black pepper sauce shito Ghana condiment shrimp spicy", sources=("culture", "research"))
recipe("fante-fante", "Fante fante fresh fish stew", "Fante fante", 45, "Fresh fish pieces|650 g|Meat & fish\nTomatoes|4|Produce\nOnion|2|Produce\nHot pepper|1|Produce\nRed palm oil|2 tbsp\nGinger|1 tsp|Produce", "Simmer onion, tomato, ginger and pepper in a little water until soft. Crush into a loose sauce, stir in palm oil, and add the fish. Cook gently until the fish flakes and serve with kenkey or rice.", style="clay", tags="Fante Central Region Ghana fresh fish red stew", sources=("research", "culture"))
recipe("kyinkyinga", "Kyinkyinga beef skewers", "Kyinkyinga", 35, "Beef steak|600 g|Meat & fish\nKuli-kuli powder|⅓ cup\nGround ginger|1 tsp\nGround chilli|1 tsp\nOnion|1|Produce\nVegetable oil|2 tbsp", "Cut beef into thin strips and thread onto skewers. Mix the groundnut cake powder, ginger, chilli and salt. Brush the beef with oil and coat in the spice mix. Grill until cooked to your preference and serve with sliced onion.", style="clay", tags="chinchinga kyinkyinga Ghana suya kebab khebab", sources=("north", "heritage"))
variant("kyinkyinga", "kyinkyinga-chicken", "Kyinkyinga chicken skewers", "Boneless chicken thighs|650 g|Meat & fish", omit=("Beef steak",), method="Thread bite-size chicken onto skewers and coat with oil and the groundnut, ginger and chilli mixture. Grill, turning, until cooked through. Serve with onion.", minutes=40)
recipe("sobolo", "Sobolo (hibiscus and ginger)", "Sobolo", 30, "Dried hibiscus petals|1 cup\nFresh ginger|1 thumb|Produce\nCloves|4\nPineapple juice|1 cup\nWater|6 cups\nSugar|to taste", "Rinse the petals, then simmer with sliced ginger and cloves and let steep. Strain, stir in pineapple juice and sweeten to taste. Chill before serving.", style="clay", servings=6, tags="sobolo bissap zobo Ghana drink roselle", sources=("heritage",))

recipe("tatale", "Tatale plantain pancakes", "Tatale", 30, "Very ripe plantains|3|Produce\nMaize flour|⅓ cup\nOnion|½|Produce\nGinger|1 tsp|Produce\nHot pepper|to taste|Produce\nVegetable oil|2 tbsp", "Mash the plantain and stir in minced onion, ginger, pepper, salt and enough flour to bind it. Spoon small rounds into a lightly oiled pan, flatten them, and cook on both sides until browned and set.", style="sun", tags="plantain pancake Ghana ripe plantain", sources=("maize", "research"))
recipe("ofam", "Ofam baked plantain loaf", "Ofam", 65, "Very ripe plantains|4|Produce\nMaize flour|½ cup\nOnion|½|Produce\nGinger|1 tbsp|Produce\nHot pepper|to taste|Produce\nRed palm oil|2 tbsp", "Mash ripe plantain with minced onion, ginger, pepper and a pinch of salt. Work in maize flour and palm oil. Bake in a small greased dish at 180°C until browned and set in the centre.", style="clay", tags="ofam plantain cake loaf Akan Ghana", sources=("maize",))
recipe("wasawasa", "Wasawasa steamed yam-flour granules", "Wasawasa", 80, "Food-grade yam flour|2 cups\nWater|as needed\nOnion|1|Produce\nHot pepper|1|Produce\nVegetable oil|3 tbsp", "Sprinkle water into the flour gradually while rubbing it into small crumbs. Sieve large lumps out. Steam the crumbs until cooked, fluff and steam again if any flour remains raw. Serve with onion and pepper softened in oil.", style="sun", tags="wasawasa northern Ghana yam flour couscous", sources=("north",))
recipe("kuli-kuli", "Kuli-kuli groundnut sticks", "Kuli-kuli", 50, "Roasted unsalted groundnuts|2 cups\nGround ginger|½ tsp\nGround chilli|to taste\nFrying oil|as needed", "Grind the groundnuts to a rough paste, knead well and squeeze out excess oil through a clean cloth. Mix in ginger, chilli and salt, then shape into slim sticks. Fry in batches until crisp and cool on a rack.", style="sun", tags="kulikuli kuli kuli peanut groundnut Northern Ghana snack", sources=("north",))
recipe("nkatie-cake", "Nkatie cake (groundnut brittle)", "Nkatie cake", 25, "Roasted groundnuts|1½ cups\nSugar|¾ cup\nWater|2 tbsp", "Dissolve sugar in water and cook it to a light caramel. Stir in the nuts and spread immediately on lightly oiled parchment. Score once slightly cooled, then break into pieces when firm.", style="sun", tags="nkatie cake peanut brittle groundnut Ghana sweet", sources=("heritage",))
recipe("atele", "Atele with pepper and fish", "Atele", 35, "Atele (prepared cassava couscous)|4 cups\nTilapia fillets|500 g|Meat & fish\nTomatoes|2|Produce\nOnion|1|Produce\nHot pepper|1|Produce\nVegetable oil|2 tbsp", "Steam prepared atele according to the pack. Season and pan-fry the fish until cooked through. Crush tomato, onion and pepper and serve over the cassava granules with the fish.", tags="akyeke attieke atele Western Ghana cassava granules", sources=("research",))
recipe("akple-fetri", "Akple with fetri detsi", "Akple", 50, "Prepared akple|4 portions\nOkra|450 g|Produce\nSmoked fish|300 g|Meat & fish\nTomatoes|3|Produce\nOnion|1|Produce\nHot pepper|1|Produce\nRed palm oil|2 tbsp", "Cook onion, pepper and tomatoes in palm oil with a splash of water. Add picked smoked fish and simmer briefly, then stir in chopped okra. Serve the glossy soup with warm akple.", tags="akpele akple fetri detsi okro ewes volta", sources=("culture", "volta"))


def international(key, name, origin, minutes, items, method, *, sources=(), **options):
    if not sources and key in SOURCES:
        sources = (key,)
    recipe(key, name, name, minutes, items, method, origin=origin, collection="International", sources=sources, **options)


international("carbonara", "Spaghetti carbonara", "Italy", 25, "Spaghetti|320 g\nGuanciale|150 g|Meat & fish\nEggs|3|Dairy & eggs\nPecorino Romano|80 g|Dairy & eggs\nBlack pepper|to taste", "Fry diced guanciale until crisp and cook spaghetti in salted water. Whisk eggs, cheese and pepper. Toss hot pasta with guanciale away from direct heat and stir in the eggs with small splashes of pasta water until glossy. Use pasteurized eggs when needed.", sources=("carbonara",), style="sun")
international("bolognese", "Pasta with bolognese ragù", "Italy", 115, "Pasta|350 g\nMinced beef|500 g|Meat & fish\nOnion|1|Produce\nCarrot|1|Produce\nCelery|1 stalk|Produce\nCrushed tomatoes|400 g\nMilk|½ cup|Dairy & eggs\nOlive oil|2 tbsp", "Soften minced onion, carrot and celery. Brown the beef, then add tomatoes and milk and gently simmer until the sauce is thick. Toss with cooked pasta and a little pasta water.", sources=("italian",), style="clay", tags="spaghetti bolognese ragu tagliatelle")
international("aglio-olio", "Spaghetti aglio e olio", "Italy", 25, "Spaghetti|320 g\nGarlic|6 cloves|Produce\nExtra-virgin olive oil|¼ cup\nChilli flakes|½ tsp\nParsley|a handful|Produce", "Cook the pasta in salted water. Gently warm minced or sliced garlic and chilli in oil until fragrant. Toss in the pasta and a little cooking water, stirring until the sauce coats the noodles. Finish with parsley.", sources=("italian",), style="sun")
international("teriyaki", "Chicken teriyaki", "Japan", 35, "Boneless chicken thighs|600 g|Meat & fish\nSoy sauce|3 tbsp\nMirin|3 tbsp\nSake|2 tbsp\nSugar|1 tbsp\nCooked rice|4 servings", "Brown chicken thighs well and cook through. Remove excess fat, pour in mixed soy sauce, mirin, sake and sugar, then simmer until glossy. Slice the chicken and serve over rice.", sources=("japanese",), tags="Japanese teriyaki chicken")
international("yakisoba", "Chicken yakisoba", "Japan", 30, "Yakisoba noodles|400 g\nChicken thighs|350 g|Meat & fish\nCabbage|200 g|Produce\nCarrot|1|Produce\nSpring onion|3|Produce\nYakisoba sauce|4 tbsp\nVegetable oil|2 tbsp", "Cut chicken small and stir-fry it until cooked through. Add finely sliced carrots and cabbage, then loosened noodles and the sauce. Keep tossing on high until evenly coated and finish with spring onion.", sources=("yakisoba",), style="clay")
international("miso-soup", "Miso soup with tofu and wakame", "Japan", 20, "Dashi stock|4 cups\nWhite or mixed miso|3 tbsp\nSilken tofu|200 g\nDried wakame|1 tbsp\nSpring onion|2|Produce", "Soak and drain wakame and cut tofu into small cubes. Warm dashi with tofu and wakame. Turn down the heat and dissolve the miso in a ladle of broth before adding it back. Finish with spring onion.", sources=("japanese",), tags="Japanese miso dashi soup")
international("bibimbap", "Beef bibimbap", "Korea", 55, "Cooked short-grain rice|4 cups\nBeef steak|350 g|Meat & fish\nSpinach|150 g|Produce\nCarrot|2|Produce\nBean sprouts|200 g|Produce\nEggs|4|Dairy & eggs\nGochujang|3 tbsp\nSesame oil|2 tbsp", "Cook each vegetable until just tender, then season lightly with sesame oil and salt. Sear thin strips of beef and cook the eggs. Arrange everything over rice and serve with gochujang to mix through.", sources=("bibimbap",))
international("pad-thai", "Prawn pad Thai", "Thailand", 40, "Flat rice noodles|250 g\nPrawns|350 g|Meat & fish\nEggs|2|Dairy & eggs\nBean sprouts|150 g|Produce\nTamarind concentrate|2 tbsp\nFish sauce|2 tbsp\nPalm sugar|2 tbsp\nRoasted peanuts|¼ cup\nLimes|2|Produce", "Soak noodles until bendable and mix tamarind, fish sauce and sugar. Stir-fry the prawns until cooked and set aside. Scramble the eggs in the wok, add noodles and sauce, then finish with sprouts, prawns, crushed peanuts and lime.", sources=("pad-thai",), style="clay", tags="pad Thai shrimp noodles tamarind")
international("thai-green-curry", "Thai green curry with chicken", "Thailand", 40, "Chicken thighs|550 g|Meat & fish\nGreen curry paste|3 tbsp\nCoconut milk|400 ml\nThai eggplants|300 g|Produce\nThai basil|1 handful|Produce\nFish sauce|1 tbsp\nCooked jasmine rice|4 servings", "Fry curry paste in some thick coconut milk until fragrant. Stir in sliced chicken, the remaining milk and eggplants, then simmer until cooked through. Balance with fish sauce and finish with basil.", sources=("green-curry",))
international("chana", "Chana masala", "India", 40, "Cooked chickpeas|3 cups\nOnion|1|Produce\nTomatoes|4|Produce\nGinger|1 tbsp|Produce\nGarlic|3 cloves|Produce\nCumin|1 tsp\nGaram masala|2 tsp\nLemon|1|Produce", "Fry chopped onion, ginger, garlic and cumin. Add tomatoes and reduce to a thick base, then add chickpeas, garam masala and a little water. Simmer until the chickpeas absorb the flavour and finish with lemon.", sources=("chana",), style="clay", tags="vegetarian chickpea curry")
international("dal", "Chana dal with spiced tempering", "India", 55, "Chana dal|1½ cups\nTurmeric|½ tsp\nOnion|1|Produce\nTomatoes|2|Produce\nGarlic|3 cloves|Produce\nCumin seeds|1 tsp\nGhee or oil|2 tbsp\nDried chilli|1", "Rinse the dal and simmer with turmeric until tender. Fry onion and tomato and stir them into the dal. In a separate small pan, sizzle cumin, garlic and dried chilli in ghee, then pour it over the cooked lentils.", sources=("dal",), style="sun")
international("biryani", "Chicken biryani", "India", 90, "Basmati rice|2 cups\nChicken thighs|700 g|Meat & fish\nPlain yoghurt|½ cup|Dairy & eggs\nOnion|2|Produce\nGinger-garlic paste|2 tbsp\nBiryani masala|2 tsp\nMint|1 handful|Produce\nGhee|2 tbsp", "Season chicken with yoghurt, ginger-garlic paste and spices. Fry sliced onions and use them to cook the chicken. Parboil rice, then layer over cooked chicken with mint and ghee. Cover tightly and steam over low heat until the rice is tender.", sources=("biryani",), style="clay", tags="biryani spiced rice chicken")
international("egusi", "Egusi soup with beef and greens", "Nigeria", 110, "Ground egusi|1 cup\nStewing beef|550 g|Meat & fish\nSpinach|300 g|Produce\nRed palm oil|4 tbsp\nOnion|2|Produce\nScotch bonnet|1|Produce\nSmoked fish|170 g|Meat & fish", "Simmer beef until tender and reserve stock. Cook crushed onion and pepper in palm oil, then add stock. Spoon in moistened egusi and let it set before stirring. Add beef, picked fish and greens and simmer until cooked.", sources=("egusi",), tags="egusi Nigeria melon seed soup", style="clay")
international("nigerian-fried-rice", "Nigerian curried chicken fried rice", "Nigeria", 35, "Cooked rice|4 cups\nChicken thighs|400 g|Meat & fish\nCarrots|2|Produce\nGreen beans|160 g|Produce\nOnion|1|Produce\nCurry powder|2 tsp\nDried thyme|½ tsp\nVegetable oil|3 tbsp", "Brown small chicken pieces and cook through. Fry the diced onion, carrot and beans with curry and thyme. Toss in chilled, properly stored rice and cook until steaming throughout, then fold in the chicken.", sources=("nigerian-rice",), style="sun")
international("ceebu-jen", "Ceebu jën with fish and vegetables", "Senegal", 105, "Fish steaks|700 g|Meat & fish\nBroken rice|2 cups\nTomato paste|3 tbsp\nCabbage|¼ head|Produce\nCarrots|2|Produce\nEggplant|1|Produce\nOnion|2|Produce\nParsley|1 bunch|Produce\nGarlic|3 cloves|Produce", "Stuff or rub fish with crushed parsley and garlic and brown it briefly. Make a tomato-onion broth and cook the large-cut vegetables and fish in it. Lift them out once tender, cook broken rice in the strained broth and serve together.", sources=("senegal",), style="clay", tags="thieboudienne ceebu jen Senegalese fish rice")
international("shakshuka", "Shakshuka", "North Africa and the Middle East", 35, "Eggs|6|Dairy & eggs\nTomatoes|650 g|Produce\nBell pepper|1|Produce\nOnion|1|Produce\nCumin|1 tsp\nPaprika|1 tsp\nOlive oil|2 tbsp", "Soften onion and pepper in oil. Add chopped tomatoes and spices and simmer until thick. Make shallow wells, crack the eggs into them, cover and cook until they reach your preferred doneness. Serve with bread.", style="clay", tags="tomato egg skillet breakfast")
international("hummus", "Lemon tahini hummus", "Levant", 15, "Cooked chickpeas|2 cups\nTahini|⅓ cup\nLemon|1|Produce\nGarlic|1 clove|Produce\nOlive oil|2 tbsp\nGround cumin|¼ tsp", "Blend chickpeas, tahini, lemon juice, garlic and cumin with a few spoonfuls of cold water. Adjust salt, lemon and water until smooth and bright. Spoon into a bowl and finish with olive oil.", style="sun", tags="hommus chickpea dip vegetarian")
international("tacos", "Chicken tacos with salsa", "Mexico-inspired", 35, "Corn tortillas|8|Bakery\nChicken thighs|600 g|Meat & fish\nOnion|1|Produce\nTomatoes|3|Produce\nLimes|2|Produce\nCoriander leaves|1 handful|Produce\nGround cumin|1 tsp\nChilli powder|1 tsp", "Season chicken with cumin, chilli, salt and lime and pan-cook it through. Rest and slice. Chop tomatoes, onion and coriander for salsa, warm the tortillas and fill each with chicken and salsa.", style="clay")
international("guacamole", "Guacamole", "Mexico", 15, "Avocados|3|Produce\nLime|1|Produce\nWhite onion|½|Produce\nCoriander leaves|1 handful|Produce\nJalapeño|1|Produce", "Mash ripe avocados with lime and salt. Fold in finely chopped onion, coriander and jalapeño, then taste and adjust. Serve immediately.", tags="avocado dip")
international("pancakes", "Buttermilk pancakes", "United States", 25, "All-purpose flour|1½ cups\nButtermilk|1¼ cups|Dairy & eggs\nEgg|1|Dairy & eggs\nButter|2 tbsp|Dairy & eggs\nBaking powder|2 tsp\nSugar|2 tbsp", "Whisk dry ingredients and mix buttermilk, egg and melted butter separately. Stir the mixtures together just until combined. Cook small ladles on a hot griddle, turning once bubbles form and the edges set.", style="sun", tags="breakfast fluffy pancakes")


def build():
    target = Path(__file__).resolve().parent / "public" / "recipe-catalog.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    data = {"sources": {key: {"title": title, "url": url} for key, (title, url) in SOURCES.items()}, "recipes": list(RECIPES.values())}
    for entry in data["recipes"]:
        if any(source not in SOURCES for source in entry["sources"]):
            raise ValueError(f"Unknown source in {entry['key']}")
    target.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for collection in ("Ghanaian", "International"):
        print(f"{collection}: {sum(entry['collection'] == collection for entry in RECIPES.values())}")


if __name__ == "__main__":
    build()
