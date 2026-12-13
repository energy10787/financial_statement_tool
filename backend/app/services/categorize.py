"""Guesses the category of a transaction from its description.

The first rule with a matching keyword wins, so exceptions come before the names they
contain: "uber eats" is dining, any other "uber" is transport. Keywords match whole words.
A keyword ending in * also matches longer words, since statements shorten names freely.
"""

import re

TRANSFER = "Transfer"
CARD_PAYMENT = "Card payment"  # mostly set by card_payments.py
INCOME = "Income"
UNCATEGORIZED = "Uncategorized"

HOUSING = "Housing"
UTILITIES = "Utilities"
GROCERIES = "Groceries"
DINING = "Dining"
TRANSPORT = "Transport"
TRAVEL = "Travel"
SHOPPING = "Shopping"
SUBSCRIPTIONS = "Subscriptions"
ENTERTAINMENT = "Entertainment"
HEALTH = "Health & fitness"
PERSONAL_CARE = "Personal care"
INSURANCE = "Insurance"
EDUCATION = "Education"
PETS = "Pets"
GIFTS = "Gifts & donations"
TAXES = "Taxes"
FEES = "Fees & interest"
CASH = "Cash withdrawal"
OTHER = "Other"

# Every category that can be chosen, in the order the dashboard lists them.
CATEGORIES = [
    HOUSING, UTILITIES, GROCERIES, DINING, TRANSPORT, TRAVEL, SHOPPING, SUBSCRIPTIONS,
    ENTERTAINMENT, HEALTH, PERSONAL_CARE, INSURANCE, EDUCATION, PETS, GIFTS, TAXES, FEES, CASH,
    OTHER, INCOME, TRANSFER, CARD_PAYMENT, UNCATEGORIZED,
]

# Only for money in, so that a fee for a payroll service is not income.
INCOME_KEYWORDS = "payroll, direct deposit, dir dep, salary, interest paid, interest earned, dividend*"

RULES: list[tuple[str, str]] = [
    # Payments to people can be for anything, so they are left for the user to categorize.
    (UNCATEGORIZED, "zelle, venmo, cash app"),
    (FEES, """
        interest charge*, finance charge*, late fee, annual fee, annual membership fee,
        foreign transaction fee, overdraft*, service charge, maintenance fee, wire fee,
        atm fee, cash advance fee, balance transfer fee
    """),
    (TRANSFER, "transfer, xfer"),
    (CASH, "atm, cash withdrawal, cash advance"),
    (TAXES, "irs, usataxpymt, franchise tax, dept of revenue, tax pymt, property tax"),
    (INSURANCE, """
        insurance, geico, progressive, state farm, allstate, liberty mutual, usaa p&c, nationwide,
        farmers ins, travelers, lemonade, metlife, aflac, northwestern mutual, erie ins*
    """),
    (DINING, """
        uber eats, ubereats, doordash*, grubhub*, postmates, seamless, caviar, toogoodtog*, tst,
        starbucks*, dunkin*, mcdonald*, chipotle*, chick-fil-a, chickfila, wendys, burger king,
        taco bell, kfc, popeyes, subway sandwich*, panera*, panda express, shake shack, five guys,
        in-n-out, sweetgreen*, cava, dominos, pizza hut, papa johns, little caesars, dennys, ihop,
        olive garden, applebees, chilis, cheesecake*, texas roadhouse, peets, blue bottle, philz,
        tim hortons, krispy kreme, baskin*, dairy queen, jersey mikes, jimmy johns, wingstop,
        raising canes, whataburger, sonic drive*, arbys, qdoba, nandos, crumbl*, insomnia cook*,
        bagel*, bakery, boba, kung fu tea, gong cha
    """),
    (SUBSCRIPTIONS, """
        netflix*, hulu*, disney plus, disneyplus, spotify*, youtube*, google one, google storage,
        google youtube, apple.com/bill, itunes*, icloud, prime video, amazon prime, amzn prime,
        audible*, kindle svcs, kindle unltd, max.com, help.max.com, hbo*, paramount+, paramount plus,
        peacock*, siriusxm*, pandora, dropbox*, adobe*, microsoft*, openai*, chatgpt*, claude.ai,
        anthropic*, github*, notion*, evernote, 1password*, nordvpn*, expressvpn, patreon*,
        substack*, medium.com, nytimes*, new york times, wsj, wall street journal, washington post,
        economist, linkedin*, duolingo*, canva*, zoom.us, zoom.com, squarespace*, godaddy*,
        namecheap*, crunchyroll*, twitch*, discord*
    """),
    (UTILITIES, """
        comcast*, xfinity*, verizon*, vzwrlss*, at&t, att, t-mobile*, tmobile*, spectrum, cox comm*,
        optimum, centurylink, frontier comm*, google fi, mint mobile, visible, cricket wireless,
        peco, pg&e, pge, con ed*, coned*, conedison, pseg, pse&g, duke energy, dominion energy,
        national grid, eversource, duquesne light, ppl electric, columbia gas, peoples gas, ugi,
        comed, xcel energy, fpl, sce, sdge, electric, energy, water, sewer, internet, utility,
        utilities, power co, waste management, republic services, trash
    """),
    (TRAVEL, """
        airbnb*, vrbo*, expedia*, booking.com, hotels.com, priceline*, kayak, marriott*, hilton*,
        hyatt*, hampton inn*, holiday inn*, sheraton, westin, best western, motel, hotel*, resort*,
        american air*, delta air*, united airlines, southwes*, jetblue*, alaska air*,
        spirit air*, frontier air*, british airways, lufthansa, air canada, airline*, airlines,
        amtrak*, hertz*, avis, enterprise rent*, budget rent*, national car*, rent-a-car,
        rent a car, turo*, greyhound, flixbus*, megabus, tsa precheck, global entry, duty free
    """),
    (TRANSPORT, """
        uber*, lyft*, costco gas, sams fuel, shell*, exxon*, exxonmobil, mobil, chevron*, bp, arco,
        sunoco*, citgo, valero*, marathon petro*, speedway, texaco, gulf oil, phillips 66, conoco,
        circle k, quiktrip, racetrac, pilot, loves travel, gas station, gas, fuel, gasoline,
        chargepoint*, electrify america, evgo, tesla supercharger, septa*, patco, mta*, njt,
        nj transit, njtransit, wmata, smartrip, bart, clipper, caltrain, mbta, cta, ventra, marta,
        transit, parking, parkmobile*, spothero*, parkwhiz, ppa, e-zpass, ezpass*, fastrak,
        sunpass, toll, tolls, turnpike, jiffy lube, valvoline, autozone, advance auto, oreilly auto,
        pep boys, car wash, dmv, citibike, citi bike, bikeshare, indego, lime, bird
    """),
    (GROCERIES, """
        instacart*, whole foods, wholefds, wholefoods, trader joe*, costco whse, costco, sams club,
        samsclub, bjs, kroger*, safeway*, albertsons, publix*, wegmans*, giant, acme, shoprite*,
        aldi*, lidl*, food lion, stop & shop, harris teeter, h mart, hmart, 99 ranch, hannaford,
        heb, h-e-b, meijer*, winn-dixie, sprouts*, fairway, weee*, freshdirect*, amazon fresh,
        amazon groce*, ralphs, vons, fred meyer, smart & final, grocery, grocer*, supermarket,
        wawa*, sheetz*, 7-eleven, 7 eleven, 7eleven, total wine, liquor*, wine & spirits
    """),
    (HEALTH, """
        cvs*, walgreens*, rite aid, pharmacy, dental, dentist*, orthodon*, hospital, medical,
        clinic, doctor, physician*, urgent care, quest diagnostics, labcorp, optometr*, vision,
        warby parker, health*, therapy, one medical, zocdoc, gym, planet fit*, la fitness,
        equinox*, orangetheory*, crossfit, peloton*, classpass*, ymca, fitness, yoga, pilates,
        climbing
    """),
    (PERSONAL_CARE, """
        sephora*, ulta*, salon, barber*, hair, haircut*, great clips, supercuts, sport clips,
        nails, nail, spa, massage, waxing, european wax, laundry, laundromat, dry clean*, cleaners
    """),
    (PETS, "petsmart*, petco*, chewy*, veterinar*, vet, pet, animal hosp*, rover.com, banfield"),
    (EDUCATION, """
        tuition, university, univ, college, school, coursera*, udemy*, navient, nelnet, mohela,
        student loan, student ln, aidvantage, khan academy
    """),
    (GIFTS, """
        donation*, charity, gofundme*, red cross, unicef, goodwill don*, church, foundation,
        1-800-flowers, hallmark, florist*, flowers
    """),
    (ENTERTAINMENT, """
        amc*, regal cinema*, regal, cinemark*, cinema*, theatre, theater, movie*, fandango*,
        ticketmaster*, stubhub*, seatgeek*, eventbrite*, axs.com, live nation, steam, steamgames*,
        steampowered*, playstation*, xbox*, nintendo*, epic games, museum, zoo, aquarium, bowling,
        golf, concert, arcade, dave & busters, topgolf*, alamo drafthouse
    """),
    (HOUSING, """
        rent, mortgage, property mgmt, property management, apartments, apts, hoa, homeowners,
        bilt, rentcafe*, avail, zillow rent*, realty, storage
    """),
    (SHOPPING, """
        amazon*, amzn*, target, walmart*, wal-mart, wm supercenter, best buy, bestbuy*, apple store,
        apple.com, ebay*, etsy*, ikea*, wayfair*, home depot, homedepot*, lowes, ace hardware,
        macys*, nordstrom*, kohls*, tj maxx, tjmaxx, marshalls, ross stores, ross, burlington,
        old navy, gap, banana republic, uniqlo*, h&m, zara, nike*, adidas*, lululemon*, rei,
        dicks sporting*, foot locker, dollar tree, dollar general, five below, family dollar,
        staples, office depot, michaels, joann, hobby lobby, barnes & noble, bookshop*, books,
        bookstore, temu*, shein*, aliexpress*, shopify*, crate & barrel, west elm, pottery barn,
        williams-sonoma, bed bath*, container store, newegg*, b&h photo, micro center, costco.com,
        wish.com, patagonia, everlane, levis, muji, daiso, miniso, department store
    """),
    # Words that say what a place sells, after all the names they could be part of.
    (DINING, """
        restaurant*, rest, cafe, coffee, espresso, tea, pizza*, pizzeria, burger*, grill, kitchen,
        diner, bistro, bar, pub, brewery, brewing, tavern, taqueria, taco*, sushi, ramen, noodle*,
        pho, thai, bbq, steakhouse, deli, eatery, sandwich*, ice cream, gelato, creamery, donut*,
        doughnut*, wings, chicken, hot pot, dumpling*, dim sum, izakaya, poke, cantina, trattoria,
        ristorante, food hall, catering, juice, smoothie*
    """),
    (GROCERIES, "market, foods, farm, farms, produce, butcher"),
    (SHOPPING, "shop, store, boutique, outlet, gifts, hardware, electronics, clothing, apparel"),
]


def _compile(keywords: str) -> re.Pattern:
    # Split by commas only, because keywords can hold several words.
    parts = [" ".join(part.split()) for part in keywords.split(",")]
    patterns = [
        re.escape(part.removesuffix("*")) + (r"\w*" if part.endswith("*") else "")
        for part in parts
    ]
    return re.compile(rf"(?<![a-z])(?:{'|'.join(patterns)})(?![a-z])")


_INCOME = _compile(INCOME_KEYWORDS)
_RULES = [(category, _compile(keywords)) for category, keywords in RULES]


def categorize(description: str, amount_cents: int) -> str:
    # Payment services put an asterisk between their own name and the shop's.
    text = " ".join(description.lower().replace("*", " ").replace("'", "").split())
    if amount_cents > 0 and _INCOME.search(text):
        return INCOME
    return next((category for category, rule in _RULES if rule.search(text)), UNCATEGORIZED)


# Payment services that print their name before the shop's.
_SERVICE = re.compile(r"^(?:sq|tst|py|sp|pp|paypal|toast|ic|bt|fs)\s?\*\s*")
_STATE = re.compile(r"\s[a-z]{2}$")


def merchant_key(description: str) -> str:
    """Reduce a description to what repeats each time, without reference or store numbers.

    Merchants keep their city, because shops can share a name.
    """
    text = " ".join(description.lower().split())
    text = re.sub(r"^\d{4}\s+", "", text)  # the reference number on Fidelity card statements
    text = _STATE.sub("", _SERVICE.sub("", text))
    words = [word for word in text.split() if not re.search(r"\d", word)]
    key = " ".join(words)
    # A check or an ATM visit says nothing about the purpose, so each one stands alone.
    if not re.search(r"[a-z]{3}", key) or re.fullmatch(r"(?:paid |atm )?(?:check|withdrawal)", key):
        return " ".join(description.lower().split())
    return key
