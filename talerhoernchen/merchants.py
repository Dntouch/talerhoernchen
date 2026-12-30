"""Local merchant aliases, matching on complete words only."""

import re
import unicodedata

# Slug, display name, debit category, aliases
BRANDS = [
    ("adobe", "Adobe", "Digitales", ["adobecc"]),
    ("aldinord", "ALDI Nord", "Lebensmittel", []),
    ("aldisud", "ALDI Süd", "Lebensmittel", ["aldi sued"]),
    ("amazon", "Amazon", "Einkäufe", ["amzn", "amazon eu", "amznmktplace"]),
    ("apple", "Apple", "Digitales", ["apple.com/bill"]),
    ("aral", "Aral", "Mobilität", []),
    ("audible", "Audible", "Digitales", []),
    ("buhl", "Buhl Data Service", "Digitales", ["buhl data", "buhldata", "buhldataservice"]),
    ("congstar", "congstar", "Telefon & Internet", []),
    ("dazn", "DAZN", "Freizeit", []),
    (
        "deutschebahn",
        "Deutsche Bahn",
        "Mobilität",
        ["db fernverkehr", "db vertrieb", "db regio"],
    ),
    ("deutschepost", "Deutsche Post", "Sonstiges", []),
    ("dhl", "DHL", "Sonstiges", []),
    ("dm", "dm", "Drogerie", ["dm-drogerie markt", "dm drogeriemarkt"]),
    ("ebay", "eBay", "Einkäufe", []),
    ("edeka", "EDEKA", "Lebensmittel", []),
    ("fraenk", "fraenk", "Telefon & Internet", []),
    ("github", "GitHub", "Digitales", []),
    ("google", "Google", "Digitales", []),
    ("ikea", "IKEA", "Wohnen", []),
    ("kaufland", "Kaufland", "Lebensmittel", []),
    ("klarna", "Klarna", "", []),
    ("lidl", "Lidl", "Lebensmittel", []),
    ("mcdonalds", "McDonald’s", "Gastronomie", ["mcdonalds"]),
    ("mediamarkt", "MediaMarkt", "Einkäufe", ["media markt"]),
    ("microsoft", "Microsoft", "Digitales", ["msft", "microsoftpayments"]),
    ("netflix", "Netflix", "Freizeit", []),
    ("o2", "O₂", "Telefon & Internet", ["telefonica germany", "telefónica germany"]),
    ("openai", "OpenAI", "Digitales", []),
    ("paypal", "PayPal", "", ["pay pal"]),
    ("penny", "PENNY", "Lebensmittel", []),
    ("rewe", "REWE", "Lebensmittel", []),
    ("rossmann", "ROSSMANN", "Drogerie", []),
    ("saturn", "SATURN", "Einkäufe", []),
    ("shell", "Shell", "Mobilität", []),
    ("simonmobile", "SIMon mobile", "Telefon & Internet", ["simonmobile"]),
    ("spotify", "Spotify", "Freizeit", []),
    ("steam", "Steam", "Freizeit", []),
    ("tmobile", "Telekom", "Telefon & Internet", ["t mobile"]),
    ("uber", "Uber", "Mobilität", []),
    ("vodafone", "Vodafone", "Telefon & Internet", []),
    ("youtube", "YouTube", "Freizeit", []),
    ("zalando", "Zalando", "Einkäufe", []),
]
# For direct payments these matches only supply artwork. Keep the original payee and category.
# Match specific companies before generic names such as "Stadtwerke" or "Parkhaus".
COMPANY_LOGOS = [
    ("ionos", "IONOS", r"ionos"),  # Also billed as 1&1 IONOS.
    ("1und1", "1&1", r"1und1|1 und 1|eins und eins"),
    ("aboutyou", "ABOUT YOU", r"about ?you"),
    ("action", "Action", r"^action(?: deutschland)?$"),
    ("adac", "ADAC", r"adac"),
    ("adobestock", "Adobe Stock", r"adobe ?stock|stock adobe com"),
    ("afra", "AFRA Fahrzeugtechnik", r"afra fahrzeugtechnik"),
    ("airbnb", "Airbnb", r"air ?bnb"),
    ("albertheijn", "Albert Heijn", r"albert ?heijn"),
    ("alditalk", "ALDI TALK", r"aldi ?talk"),
    ("aliexpress", "AliExpress", r"ali ?express"),
    ("allego", "Allego", r"^allego(?:$| holding| b v| charging)"),
    ("allianz", "Allianz", r"^allianz(?! f(?:ü|ue)r\b)"),
    ("alnatura", "Alnatura", r"alnatura"),
    ("amazonprime", "Amazon Prime", r"(?:amazon|amzn) ?prime|prime video"),
    ("americanexpress", "American Express", r"american ?express|^amex"),
    ("aok", "AOK", r"^aok|allgemeine ortskrankenkasse"),
    ("apollo", "Apollo", r"^apollo(?:$| optik\w*| group| brillen| \d+)"),
    (
        "apowesel",
        "Apotheke am Berliner-Tor-Platz",
        r"apotheke am berliner tor platz|apoth am berl tor wallstr(?:asse)? 4",
    ),
    ("appletv", "Apple TV+", r"apple ?tv"),
    ("arag", "ARAG", r"arag"),
    ("arduinoprojekte", "Arduino-Projekte.info", r"arduino projekte (?:info|cottbus)"),
    ("avia", "AVIA", r"avia"),
    ("axa", "AXA", r"axa"),
    ("backwerk", "BackWerk", r"^backwerk(?:$| gmbh| filiale| \d+)"),
    ("baederservice", "Bäder Service Niederrhein", r"b(?:ä|ae)der ?service niederrhein"),
    ("bahia", "Bocholter Bäder – Bahia", r"bocholter b(?:ä|ae)der|bahia bocholt|genusswelten bocholt"),
    ("barmer", "BARMER", r"^barmer(?:$| gek| ersatzkasse| krankenkasse| pflegekasse)"),
    ("bartz", "Haus des Kindes Bartz", r"haus des kindes (?:bartz|b dinslaken)"),
    ("bauhaus", "BAUHAUS", r"bauhaus"),
    ("bbbank", "BBBank", r"bb ?bank|badische beamtenbank"),
    ("berensen", "Berensen Dinslaken", r"^(?:leder )?berensen (?:dinslaken|gmbh)"),
    ("berlyn", "Berlyn Mode", r"berlyn ?mode"),
    ("bestseller", "BESTSELLER", r"^bestseller(?:$| a ?s)"),
    ("bfs", "BFS health finance", r"bfs health finance"),
    ("bigdirekt", "BIG direkt gesund", r"big direkt gesund"),
    (
        "biotopwildpark",
        "Biotopwildpark Anholter Schweiz",
        r"biotop ?wildpark (?:isselburg|anholter schweiz)",
    ),
    ("bistummuenster", "Bistum Münster", r"bistum m(?:ü|ue|u)nster"),
    ("bitwarden", "Bitwarden", r"bitwarden"),
    ("blau", "Blau", r"^blau(?:$| de| mobilfunk| mobile| service)"),
    ("bodymed", "Bodymed", r"bodymed"),
    ("bolt", "Bolt", r"^bolt(?:$| eu| technology| services| operations| ride| food| scooter\w*)"),
    ("booking", "Booking.com", r"booking ?com|booking bv"),
    (
        "botzenhardt",
        "Tierarztpraxis Botzenhardt",
        r"tierarzt(?:praxis)? (?:dr )?botzenhardt|tierarztpraxis botzenha dinslaken",
    ),
    ("bp", "BP", r"^bp(?:$| tankstelle| express| europa| nederland)"),
    ("brauhaus", "Brauhaus Bernkastel-Kues", r"brauhaus bernkastel ku(?:es)?"),
    (
        "buesch",
        "Bäckerei Büsch",
        r"b(?:ä|ae)ckerei b(?:ü|ue)sch|^b(?:ü|ue)sch (?:gmbh|back\w*|b(?:ä|ae)ckerei)",
    ),
    ("bufkes", "Bufkes", r"bufkes"),
    ("bundeskasse", "Bundeskasse", r"^bundeskasse"),
    ("burgerking", "Burger King", r"burger ?king"),
    ("ca", "C&A", r"c und a|^c a"),
    ("cardpoint", "Cardpoint", r"^cardpoint(?:$| ga| gmbh)"),
    ("centro", "Westfield Centro Oberhausen", r"centro oberhausen|westfield centro"),
    ("cewe", "CEWE", r"cewe"),
    ("christ", "CHRIST", r"^christ(?:$| juweliere| uhren| de)"),
    ("cinemaxx", "CinemaxX", r"cinemaxx"),
    ("cloudflare", "Cloudflare", r"cloud ?flare"),
    ("coeo", "coeo Inkasso", r"coeo inkasso"),
    ("comdirect", "comdirect", r"comdirect"),
    ("comet", "Comet Cinecenter Wesel", r"comet (?:cine ?center|kinos?) wesel"),
    ("commerzbank", "Commerzbank", r"commerzbank"),
    ("consors", "Consorsbank", r"consors ?bank"),
    ("contipark", "Contipark", r"contipark"),
    ("cosmosdirekt", "CosmosDirekt", r"cosmos ?direkt|cosmos \w*versicherung"),
    ("cruse", "CRUSE Dinslaken", r"cruse dinslaken"),
    ("dak", "DAK-Gesundheit", r"^dak|deutsche angestellten krankenkasse"),
    ("daytona", "Daytona Kartbahn Essen", r"daytona kart ?bahn essen"),
    ("debeka", "Debeka", r"debeka"),
    ("decathlon", "Decathlon", r"decathlon"),
    ("deezer", "Deezer", r"deezer"),
    ("defretpot", "De Fretpot Hollum", r"de fretpot hollum"),
    ("deichmann", "Deichmann", r"^deichmann"),
    ("dejong", "Hotel de Jong Ameland", r"hotel (?:rest(?:aurant)? )?de jong (?:nes|ameland)"),
    ("denns", "Denns BioMarkt", r"denn ?s(?:$| bio\w*)"),
    ("deutschebank", "Deutsche Bank", r"deutsche bank"),
    ("deutschegiganetz", "Deutsche GigaNetz", r"deutsche giga ?netz"),
    ("devk", "DEVK", r"devk"),
    ("dfv", "Deutsche Familienversicherung", r"deutsche familienversicherung"),
    (
        "diesued",
        "DIE SÜD Versicherungen",
        r"die s(?:ü|ue)d versicherungen|^s(?:ü|ue|u)ddeutsche versicherungen a ?g$",
    ),
    ("dinamare", "DINamare", r"dinamare"),
    ("dinarena", "DINarena Dinslaken", r"(?:din ?(?:arena|sport shop)|eis ?(?:sport)?halle) dinslaken"),
    (
        "dinos",
        "Dino’s Diner – Dinosaurierpark Teufelsschlucht",
        r"dino ?s diner (?:bollendorf|ernzen)|dinosaurierpark teufelsschlucht",
    ),
    ("disneyplus", "Disney+", r"disney ?plus|disneypluscom"),
    ("dkb", "DKB", r"dkb|deutsche kreditbank"),
    ("docmorris", "DocMorris", r"doc ?morris"),
    ("dominos", "Domino’s", r"domino ?s"),
    ("douglas", "Douglas", r"^douglas|parf(?:ü|ue)merie douglas"),
    ("dpd", "DPD", r"dpd"),
    ("dps", "Dinslakener Parkhaus", r"dinslakener parkhaus"),
    (
        "dpsg",
        "Deutsche Pfadfinderschaft Sankt Georg",
        r"deutsche pfadfinderschaft (?:sankt|st) georg|^dpsg|^deutsche pfadfinder$",
    ),
    ("dropbox", "Dropbox", r"drop ?box"),
    ("drv", "Deutsche Rentenversicherung", r"deutsche rentenversicherung|^drv bund"),
    (
        "dvg",
        "Duisburger Verkehrsgesellschaft",
        r"duisburger verkehrsgesellschaft|^dvg(?:$| duisburg)|mydvg",
    ),
    ("ea", "EA", r"electronic arts|^ea(?:$| games| sports| swiss| play)"),
    ("easynews", "Easynews", r"easynews"),
    ("easypark", "EasyPark", r"easy ?park"),
    ("eduki", "eduki", r"eduki|lehrerkolleg lk"),
    ("eisprinzessin", "eisprinzessin.at", r"eisprinzessin at"),
    ("eksvoerde", "Erich Kästner-Schule Voerde", r"^erich k(?:ä|ae)stner schule(?: voerde)?$"),
    ("enbw", "EnBW", r"enbw"),
    ("enovos", "Enovos", r"^enovos(?:$| deutschland| luxembourg| energie)"),
    ("eon", "E.ON", r"e ?on"),
    ("epicgames", "Epic Games", r"epic ?games"),
    ("eplus", "E-Plus", r"^e ?plus(?:$| service| mobilfunk)"),
    ("erenja", "Erenja", r"erenja"),
    ("ergo", "ERGO", r"^ergo(?:$| (?:direkt|group|\w*versicherung\w*))"),
    ("ernsting", "Bäckerei Ernsting", r"b(?:ä|ae)ckerei (?:konditorei )?ernsting"),
    ("ernstingsfamily", "Ernsting’s family", r"ernsting ?s fam(?:ily)?"),
    ("ersatzteilshop", "K11 Ersatzteilshop", r"k11 ersatzteilshop"),
    ("escooterkassel", "E-Scooter Center Kassel", r"e ?scooter center kassel"),
    ("esso", "Esso", r"esso"),
    ("etsy", "Etsy", r"etsy"),
    ("europcar", "Europcar", r"europcar"),
    ("eurowings", "Eurowings", r"eurowings"),
    ("evkln", "MVZ EVKLN Duisburg", r"mvz evkln duisburg"),
    ("ewe", "EWE", r"^ewe"),
    ("expedia", "Expedia", r"expedia"),
    ("fairparken", "fair parken", r"^fair ?parken(?:$| gmbh)"),
    ("familienkasse", "Familienkasse", r"familien ?kasse"),
    (
        "arbeitsagentur",
        "Bundesagentur für Arbeit",
        r"bundesagentur f(?:ü|ue)r arbeit",
    ),
    ("fettekuh", "Die Fette Kuh Köln", r"die fette kuh k(?:ö|oe)ln"),
    ("fielmann", "Fielmann", r"^fielmann"),
    ("finanzamt", "Finanzamt", r"finanzamt|finanzkasse"),
    ("fitforme", "FitForMe", r"^fitforme$|fit ?for ?me b ?v"),
    ("flaschenpost", "flaschenpost", r"flaschenpost"),
    ("flink", "Flink", r"^flink(?:$| grocery| groceries| supermarkt| gmbh| se)|goflink"),
    ("flixbus", "FlixBus", r"flix ?bus|flixmobility"),
    ("franck", "Café Franck Köln", r"caf[eé] franck k(?:ö|oe)ln"),
    ("freenet", "freenet", r"freenet"),
    ("fressnapf", "Fressnapf", r"fressnapf"),
    ("galeria", "GALERIA", r"^galeria(?:$| kaufhof| karstadt| de)"),
    ("gar", "GAR Hünxe", r"^gar mbh$|gar (?:mbh lise meitner str(?:asse)? 1|h(?:ü|ue)nxe)"),
    ("gelato", "Gelato ASA", r"gelato asa"),
    ("getraenkehoffmann", "Getränke Hoffmann", r"getr(?:ä|ae)nke hoffmann"),
    ("globalvillage", "Global Village GmbH", r"global village gmbh"),
    ("globus", "Globus", r"globus"),
    ("gls", "GLS", r"^gls(?! (?:bank|gemeinschaftsbank)\b)|general logistics systems"),
    (
        "glueckauf",
        "Glückauf-Apotheke Dinslaken",
        r"^gl(?:ü|ue)ckauf apotheke (?:dinslaken|hiesfeld|innenst)$",
    ),
    (
        "gothaer",
        "Gothaer",
        r"(?:barmenia ?)?gothaer(?:$| allgemein\w*| \w*versicherung\w*| finanz\w*)",
    ),
    ("groos", "Schreibwaren Groos Voerde", r"schreibwaren groos voerde"),
    (
        "haarwerkstatt",
        "Haarwerkstatt Tanja Arendt",
        r"haarwerkstatt tanja (?:arendt|ar h(?:ü|ue|u)nxe)",
    ),
    ("haftpflichtkasse", "Die Haftpflichtkasse", r"^die haftpflichtkasse|haftpflichtkasse vvag"),
    ("hagebau", "hagebau", r"hagebau(?:markt)?"),
    ("hallenbad", "Hallenbad Voerde", r"hallenbad voerde"),
    ("hallesche", "Hallesche", r"^hallesche(?:$| l(?:ö|oe)ffelstr(?:asse)?| krankenversicherung)"),
    ("hansemerkur", "HanseMerkur", r"hanse ?merkur"),
    ("heidepark", "Heide Park Resort", r"heide ?park (?:resort|soltau)"),
    ("helios", "Helios Kliniken", r"helios (?:kliniken|klinik|klinikum)"),
    ("helvetia", "Helvetia", r"^helvetia(?:$| schweizerische| \w*versicherung\w*)"),
    ("hermes", "Hermes", r"^hermes(?:$| germany| paket\w*| logistik\w*| versand\w*| de)"),
    ("hetzner", "Hetzner", r"^hetzner(?:$| online| cloud)"),
    ("hirschvoerde", "Hirsch-Apotheke Voerde", r"^hirsch apotheke(?: voerde)?$"),
    ("hit", "HIT", r"^hit(?:$| markt| supermarkt| handelsgruppe| verbrauchermarkt| \d+)"),
    ("hm", "H&M", r"h und m|^h m|hennes (?:und )?mauritz"),
    ("hollmann", "Hollmann Presse", r"hollmann (?:buch und )?presse"),
    ("hornbach", "HORNBACH", r"hornbach"),
    ("hosteurope", "Host Europe", r"host ?europe"),
    ("hotwash", "HotWash", r"hot ?wash"),
    ("houseofu", "House of U", r"house of u"),
    ("hubertusvoerde", "Hubertus-Apotheke Voerde", r"hubertus apotheke (?:voerde|spellen)"),
    ("huelsermann", "Hülsermann Voerde", r"h(?:ü|ue)lsermann voerde"),
    ("huk24", "HUK24", r"huk ?24"),
    ("hukcoburg", "HUK-COBURG", r"huk ?coburg"),
    ("hvb", "HypoVereinsbank", r"hypo ?vereinsbank|unicredit bank|^hvb$"),
    ("hyland", "Hyland Software", r"hyland software"),
    ("ikk", "IKK", r"^ikk|innungskrankenkasse"),
    (
        "immergruen",
        "immergrün Energie",
        r"^immergr(?:ü|ue)n(?:$| energie)"
        r"|rheinische elektrizit(?:ä|ae|a)ts und gasversorgungs ?gesellschaft",
    ),
    ("ing", "ING", r"^ing(?:$| diba| bank| deutschland)|^ingdiba"),
    ("intersport", "INTERSPORT", r"intersport"),
    ("irrland", "Irrland", r"^irrland(?:$| gmbh| kevelaer)"),
    ("janitos", "Janitos", r"janitos"),
    ("jdsports", "JD Sports", r"jd ?sports|^jd oberhausen"),
    ("jeansfritz", "Jeans Fritz", r"jeans ?fritz"),
    ("jet", "JET", r"^jet(?:$| tank\w*| station| deutschland| energy| \d+)"),
    ("jumbo", "Jumbo Supermarkten", r"^jumbo(?:$| supermarkt(?:en)?| supermarket)"),
    ("jysk", "JYSK", r"jysk"),
    (
        "kaiserberg",
        "Tierklinik Kaiserberg",
        r"tierklinik (?:am )?kaiserberg|^tier(?:ä|ae)rztl klinik duisburg$",
    ),
    ("kamps", "Bäckerei Kamps", r"b(?:ä|ae)ckerei kamps|^kamps(?:$| back\w*| gmbh| b(?:ä|ae)ckerei)"),
    ("kartarena", "Kartarena Dinslaken", r"kart ?arena dinslaken"),
    ("kfc", "KFC", r"kfc|kentucky fried chicken"),
    ("kids", "Anja’s Kids on Ice", r"anja ?s kids on ice"),
    ("kik", "KiK", r"^kik"),
    ("kkh", "KKH", r"^kkh|kaufm(?:ä|ae)nnische krankenkasse"),
    ("klarmobil", "klarmobil", r"klar ?mobil"),
    ("klr", "KLR Therapie & Gesundheit", r"klr therapie (?:und )?gesundheit"),
    ("knaus", "KNAUS Campingpark", r"knaus camping(?:park)?"),
    ("kodi", "KODi", r"^kodi(?:$| diskont\w*| fil\w*| \d+)"),
    ("kraemer", "Krämer Pferdesport", r"kr(?:ä|ae)mer pferdesport|mega ?store schermbeck"),
    ("kreiswesel", "Kreis Wesel", r"kreis wesel"),
    ("ks", "Kraftfahrer-Schutz", r"kraftfahrer ?schutz|ks auxilia"),
    ("kunstkitchen", "Kunst & Kitchen", r"kunst (?:en|und) kitchen"),
    ("landal", "Landal", r"landal"),
    (
        "landeshauptkassenrw",
        "Landeshauptkasse NRW",
        r"landeshauptkasse (?:des landes )?(?:nordrhein ?westfalen|nrw)"
        r"|^landeshauptkasse des landes$|^landeskasse d(?:ü|ue)sseldorf$",
    ),
    ("lang", "Sanitätshaus Lang Voerde", r"sanit(?:ä|ae)tshaus lang voerde"),
    ("laselva", "De Leistert – La Selva", r"de leistert la selva|la selva roggel"),
    ("lauschke", "Lauschke Caravan und Freizeit", r"lauschke caravan"),
    ("lavita", "LaVita", r"^lavita(?:$| gmbh| kumhausen)"),
    ("lesezeit", "Lesezeit Voerde", r"lesezeit voerde"),
    ("lichtblick", "LichtBlick", r"^lichtblick(?:$| se| energie\w*| strom)"),
    ("lichtburg", "Lichtburg Dinslaken", r"lichtburg (?:center )?dinslaken"),
    ("lidlconnect", "Lidl Connect", r"lidl ?connect"),
    ("lieferando", "Lieferando", r"lieferando"),
    ("liveself", "Live Self", r"^live ?self$|liveself co"),
    ("losteria", "L’Osteria", r"l ?osteria"),
    ("lufthansa", "Lufthansa", r"lufthansa"),
    ("lvm", "LVM", r"^lvm"),
    ("maingau", "MAINGAU Energie", r"maingau energie"),
    ("mainova", "Mainova", r"mainova"),
    ("malzers", "Malzers", r"malzer ?s"),
    ("mandalika", "Mandalika Outdoor", r"mandalika outdoor"),
    ("marktkauf", "Marktkauf", r"marktkauf"),
    ("mars", "mars kinotickets.online", r"mars kinotickets online|^kinotickets online"),
    ("maseizik", "Der Maseizik", r"^der maseizik$"),
    ("mastercard", "Mastercard", r"^master ?card(?:$| europe| international| inc)"),
    ("matten", "Autohaus Matten", r"autohaus matten"),
    ("mediafix", "MEDIAFIX", r"mediafix"),
    ("metro", "METRO", r"^metro(?:$| deutschland| cash| gast\w*| ag| gro(?:ß|ss)markt| \d+)"),
    ("michelbrink", "Michelbrink", r"^michelbrink$|michelbrink gmbh"),
    ("miles", "MILES", r"^miles(?:$| mobility| carsharing)"),
    ("ming", "China Restaurant Ming Dinslaken", r"china ?restaurant ming dinslaken"),
    ("minter", "Imbiss Minter", r"imbiss minter"),
    ("misterspex", "Mister Spex", r"mister ?spex"),
    ("momox", "momox", r"momox"),
    ("moviepark", "Movie Park Germany", r"movie ?park (?:germany|bottrop)"),
    ("muelheim", "Stadt Mülheim an der Ruhr", r"stadt(?:kasse)? m(?:ü|ue)lheim an der ruhr"),
    (
        "mueller",
        "Müller",
        r"^m(?:ü|ue)ller(?:$| drogerie\w*| handels\w*| holding| ltd| filiale| \d+)"
        r"|drogerie(?:markt)? m(?:ü|ue)ller",
    ),
    ("myminifactory", "MyMiniFactory", r"my ?mini ?factory"),
    (
        "mykonos",
        "Taverna Mykonos Voerde",
        r"taverna mykonos voerde|^restaurant taverna mykonos$",
    ),
    ("n26", "N26", r"n26"),
    ("nabucasa", "Nabu Casa", r"nabu ?casa"),
    ("nadelspiel", "Nadel-Spiel Voerde", r"nadel spiel (?:voerde|inh gerd fey)"),
    ("nanunana", "Nanu-Nana", r"nanu ?nana"),
    ("netto", "Netto Marken-Discount", r"netto marken ?discount"),
    ("nettohund", "Netto mit Hund", r"netto (?:mit (?:dem )?hund|aps|supermarkt|stavenhagen|scottie)"),
    ("niag", "NIAG", r"niag|niederrheinische verkehrsbetriebe"),
    ("nintendo", "Nintendo", r"nintendo"),
    (
        "nispa",
        "Niederrheinische Sparkasse RheinLippe",
        r"^niederrheinische sparkasse rhein ?lippe|nispa",
    ),
    ("nordsee", "NORDSEE", r"^nordsee(?:$| gmbh| restaurant\w*| fisch\w*| \d+)"),
    ("norma", "NORMA", r"^norma(?:$| lebensmittel\w*| filial\w*| markt| echternacherb(?:r(?:ü|ue)ck)?| \d+)"),
    (
        "restaurantobelink",
        "Restaurant Obelink",
        r"restaurant obelink|egbers food service (?:winterswijk|b ?v)",
    ),
    ("obelink", "Obelink", r"obelink"),
    ("obi", "OBI", r"obi"),
    ("octopus", "Octopus Energy", r"octopus ?energy"),
    ("only", "ONLY", r"^only$"),
    ("orderyoyo", "OrderYOYO", r"order ?yoyo"),
    ("otelo", "otelo", r"otelo"),
    ("otto", "OTTO", r"^otto(?:$| de| gmbh| payments| versand| group| marketplace)|^ottoversand"),
    ("paramountplus", "Paramount+", r"paramount ?plus|paramount streaming"),
    ("perfunctio", "PPS Perfunctio Payment Services", r"perfunctio payment services"),
    ("pferdefreunde", "Pferdefreunde Emmelsum", r"pferdefreunde emmelsum"),
    ("pflanzgarten", "Der Pflanzgarten", r"^der pflanzgarten(?: dinslaken)?$"),
    ("phantasialand", "Phantasialand", r"phantasialand|parkplatz mystery br(?:ü|ue)hl"),
    ("picnic", "Picnic", r"picnic"),
    ("pizzahut", "Pizza Hut", r"pizza ?hut"),
    ("playstation", "PlayStation", r"play ?station|sony interactive entertainment|^psn$"),
    ("plushollum", "PLUS Hollum", r"plus hollum"),
    ("plusnl", "PLUS Phicoop", r"plus phicoop"),
    ("poco", "POCO", r"^poco(?:$| einrichtung\w*| dom(?:ä|ae)ne| markt| \d+)"),
    ("postbank", "Postbank", r"postbank"),
    ("powerprint", "PowerPrint", r"^power ?print(?:$| wesel| e k)"),
    (
        "praxisterai",
        "Zahnmedizinische Praxis am Rathaus S. Terai",
        r"zahnmedizinische praxis am rathaus (?:s )?terai|^zahnmedizinische praxis am$|^shafiq terai$",
    ),
    (
        "premiumkino",
        "PREMIUM Entertainment",
        r"^(?:uzr )?premium (?:entertainment(?: gmbh)?|entertainme hamburg)$",
    ),
    ("primark", "Primark", r"primark"),
    ("princenkeet", "De Princen Keet", r"de princen keet"),
    (
        "puzzles",
        "Gaststätte Puzzles",
        r"puzzles alte h(?:ü|ue| )nxer str(?:asse)? 114|gastst(?:ä|ae)tte puzzles",
    ),
    ("pvsbayern", "PVS Bayern", r"pvs bayern"),
    (
        "rcibanque",
        "RCI Banque – Mobilize Financial Services",
        r"rci banque|mobilize financial services",
    ),
    ("residenz", "Residenz Köln – ASTOR Film Lounge", r"residenz k(?:ö|oe)ln (?:eine )?ast(?:or)?"),
    ("revolut", "Revolut", r"revolut"),
    ("rheinbahn", "Rheinbahn", r"rheinbahn"),
    ("rheinboellen", "Autohof Rheinböllen", r"autohof rheinb(?:ö|oe)llen"),
    ("rituals", "Rituals", r"rituals"),
    ("riverty", "Riverty", r"riverty"),
    ("roadhouse", "Roadhouse Wognum", r"roadhouse (?:snacks and (?:diner )?)?wognum"),
    ("rochus", "Rochus-Apotheke", r"rochus ?apotheke"),
    ("roller", "ROLLER", r"^roller(?:$| gmbh| m(?:ö|oe)bel\w*| markt| \d+)"),
    ("roompot", "Roompot", r"roompot"),
    ("rtlplus", "RTL+", r"rtl ?plus|plus rtl de"),
    ("ruehl", "Fleischerei Rühl", r"r(?:ü|ue)hl fleisch|fleischerei (?:arnd )?r(?:ü|ue)hl"),
    ("ruehlsbestes", "Rühls Bestes", r"r(?:ü|ue|u)hls bestes|ruehl24"),
    ("rundfunk", "Rundfunkbeitrag", r"^rundfunkbeitrag\w*|ard zdf deutschlandradio|^beitragsservice"),
    ("rv", "R+V", r"^r (?:und )?v(?:$| allgemein\w*| \w*versicherung\w*)|^ruv versicherung"),
    ("rwe", "RWE", r"rwe"),
    ("ryanair", "Ryanair", r"ryan ?air"),
    ("salzvital", "SalzVital Voerde", r"salz ?vital voerde"),
    ("santander", "Santander", r"^santander(?:$| consumer| bank)"),
    ("scalable", "Scalable Capital", r"scalable ?capital"),
    (
        "schollin",
        "Bäckerei Schollin",
        r"(?:holzofen)?b(?:ä|ae|a)ckerei schollin|^schollin(?:$| gmbh| filiale| voerde| dinslaken)",
    ),
    ("schuelerhilfe", "Schülerhilfe", r"sch(?:ü|ue)lerhilfe"),
    ("schueren", "Ihr Bäcker Schüren", r"b(?:ä|ae)cker sch(?:ü|ue)ren"),
    ("schufa", "SCHUFA", r"schufa"),
    (
        "schulteortbeck",
        "Blumen Schulte-Ortbeck",
        r"blumen schulte ortbeck|schulte ortbeck gartenbau|^christoph schulte ortbeck$",
    ),
    (
        "sdk",
        "Süddeutsche Krankenversicherung",
        r"s(?:ü|ue|u)ddeutsche krankenversicherung|^sdk(?:$| krankenversicherung)",
    ),
    ("selgros", "Selgros", r"selgros"),
    ("senec", "SENEC", r"^senec(?:$| gmbh)"),
    ("sevink", "Camping Sevink Molen", r"camping sevink m(?:ö|o|oe)ll?en?"),
    ("shopapotheke", "Shop Apotheke", r"shop ?apotheke|redcare pharmacy"),
    ("siemes", "Siemes Schuhcenter", r"schuhhaus siemes|siemes schuhcenter"),
    ("signaliduna", "SIGNAL IDUNA", r"signal ?iduna"),
    ("simde", "sim.de", r"^sim de|^simde"),
    ("simpel", "Campingplatz Auf dem Simpel", r"campingplatz auf dem simpel?|^campingplatz soltau$"),
    ("sixt", "SIXT", r"sixt"),
    ("sky", "Sky", r"^sky(?:$| deutschland| ticket| tv| abo| satellite| entertainment| streaming)"),
    ("smythstoys", "Smyths Toys", r"smyths toys"),
    ("snuusterij", "De Snuusterij", r"de snuusterij"),
    ("sostrene", "Søstrene Grene", r"s(?:ø|ö|oe|o)strene ?grene"),
    ("spangenberg", "Blumen Spangenberg", r"blumen spangenberg"),
    ("spar", "SPAR", r"^spar(?:$| enjoy| supermarkt| markt)"),
    ("sparkasse", "Sparkasse", r"(?:kreis|stadt)?sparkasse"),
    ("spreadshirt", "Spreadshirt", r"sprd net ag|spreadshirt"),
    ("stadtdinslaken", "Stadt Dinslaken", r"stadt(?:kasse)? dinslaken"),
    ("stadtduisburg", "Stadt Duisburg", r"stadt(?:kasse)? duisburg"),
    ("stadtoberhausen", "Stadt Oberhausen", r"stadt oberhausen"),
    ("stadtvoerde", "Stadt Voerde", r"stadt voerde"),
    ("stadtwerkedinslaken", "Stadtwerke Dinslaken", r"stadtwerke dinslaken"),
    ("stadtwerkevoerde", "Stadtwerke Voerde", r"stadtwerke voerde"),
    ("stadtwerkewesel", "Stadtwerke Wesel", r"stadtwerke wesel"),
    ("stadtwesel", "Stadt Wesel", r"stadt(?:kasse)? wesel"),
    ("starbucks", "Starbucks", r"starbucks"),
    ("stettler", "Weingut Stettler Lieser", r"weingut (?:p )?stettler (?:lieser|s(?:ö|oe)hne)"),
    ("stevenshuelsdonk", "Stevens & Hülsdonk", r"stevens (?:und )?h(?:ü|ue)lsdonk"),
    ("stewes", "STEWES", r"^stewes(?: dinslaken| wesel)?$|bau[cz]entrum stewes"),
    ("strauss", "Strauss Workwear", r"engelbert strauss|strauss (?:deutschland|workwear)"),
    ("strato", "STRATO", r"^strato(?:$| ag| gmbh| hosting| de)"),
    ("stripe", "Stripe", r"^stripe(?:$| payments| technology| inc)"),
    ("subway", "Subway", r"subway"),
    ("sumup", "SumUp", r"^sum ?up(?:$| eu| payments| limited| ltd)"),
    ("suziesfarm", "Suzie’s Farm", r"suzie ?s farm"),
    ("tabakstube", "Tabakstube in der Altstadt", r"tabakstube in der altstadt"),
    ("takko", "Takko", r"takko"),
    ("targobank", "TARGOBANK", r"targo ?bank"),
    ("tchibo", "Tchibo", r"tchibo"),
    ("tedi", "TEDi", r"^tedi"),
    ("tegut", "tegut", r"tegut"),
    ("temu", "Temu", r"temu"),
    ("tenhave", "Modepartner ten Have", r"modepartner ten have"),
    ("tesla", "Tesla", r"tesla"),
    ("teslabs", "Teslabs", r"teslabs"),
    (
        "teufelsschlucht",
        "Naturparkzentrum Teufelsschlucht",
        r"naturparkzent teufelss? ernzen|parken teufelsschlucht ernzen"
        r"|naturparkzentrum teufelsschlucht",
    ),
    ("thalia", "Thalia", r"thalia"),
    ("tibber", "Tibber", r"tibber"),
    ("ticketpay", "TicketPAY", r"ticket ?pay"),
    ("tigerjump", "Tiger Jump", r"tiger ?jump"),
    (
        "tk",
        "TK – Techniker Krankenkasse",
        r"techniker ?krankenkasse|^tk(?:$| gesundheit| krankenkasse)",
    ),
    ("tobebox", "TobeBox Oberhausen", r"tobebox oberhausen|hifima gmbh weierstr(?:asse|ae) 96"),
    ("toom", "toom Baumarkt", r"toom"),
    ("toros", "Toros Döner Voerde", r"^toros d(?:ö|oe)ner(?:$| voerd?e| bahnhofstr(?:asse)? 74)"),
    ("totalenergies", "TotalEnergies", r"total ?energies|total tankstelle"),
    ("traderepublic", "Trade Republic", r"trade ?republic"),
    (
        "trinkgutarici",
        "Getränkesupermarkt Arici",
        r"(?:getr(?:ä|ae)nke ?(?:super ?)?markt|trink ?gut) arici",
    ),
    ("trinkgut", "trinkgut", r"trink ?gut|^getr(?:ä|ae| )nke ?super ?markt voerde$"),
    ("tuevnord", "TÜV NORD", r"t(?:ü|ue)v nord"),
    ("tui", "TUI", r"^tui|tuifly"),
    ("tvvoerde", "TV Voerde", r"tv voerde"),
    ("twitch", "Twitch", r"twitch"),
    ("ubisoft", "Ubisoft", r"ubisoft"),
    ("ukv", "Union Krankenversicherung", r"union krankenversicherung|^ukv$"),
    ("ups", "UPS", r"ups|united parcel service"),
    ("valve", "Valve Corporation", r"valve corporation"),
    ("vattenfall", "Vattenfall", r"vattenfall"),
    ("vertbaudet", "vertbaudet", r"vertbaudet"),
    ("visa", "Visa", r"^visa(?:$| europe| payments| international| inc)"),
    ("vbrheinlippe", "Volksbank Rhein-Lippe", r"volksbank rhein ?lippe"),
    ("volksbank", "Volksbank", r"volksbank(?:en)?|volks und raiffeisenbank|raiffeisenbank"),
    ("volkswohlbund", "VOLKSWOHL BUND", r"volkswohl ?bund"),
    ("vorstius", "2-Rad Vorstius", r"(?:2|zwei) ?rad vorstius"),
    ("voswinkel", "Sport Voswinkel", r"sport voswinkel"),
    ("vreehorst", "Camping Vreehorst", r"camping vreehorst"),
    ("vrr", "VRR", r"vrr|verkehrsverbund rhein ruhr"),
    ("vuurtoren", "Onder de Vuurtoren Hollum", r"onder de vuurtoren hollum"),
    ("vuurtorenmuseum", "Vuurtoren Hollum", r"^vuurtoren hollum$"),
    ("wagenborg", "Wagenborg Passagiersdiensten", r"wagenborg passagiersdiensten"),
    ("wasservoerde", "Wasserversorgung Voerde", r"wasserversorgung voerde"),
    ("waterdrop", "waterdrop", r"^waterdrop(?:$| microdrink| gmbh| de)"),
    ("wdr", "WDR", r"westdeutscher rundfunk|wdr"),
    ("weselmed", "WeselMED", r"wesel ?med"),
    ("westfalen", "Westfalen", r"^westfalen(?:$| ag| tank\w*| station| gas)"),
    ("westnetz", "Westnetz", r"westnetz"),
    ("wheelheels", "Wheelheels", r"wheelheels"),
    ("winzerverein", "Hotel Winzerverein", r"hotel winzerverein"),
    ("wolt", "Wolt", r"^wolt"),
    ("woolworth", "Woolworth", r"woolworth"),
    ("workhuman", "Workhuman", r"workhuman"),
    ("wow", "WOW", r"^wow(?:$| tv| sky| streaming)|wowtv"),
    ("wuestenrot", "Wüstenrot Bausparkasse", r"w(?:ü|ue)stenrot bausparkasse|^w(?:ü|ue)stenrot$"),
    ("xbox", "Xbox", r"xbox"),
    ("xxxlutz", "XXXLutz", r"xxx ?lutz"),
    ("yello", "Yello", r"^yello(?:$| strom| energie\w*| gas)"),
    ("zara", "Zara", r"^zara(?:$| de| deutschland| home| oberhausen| \d+)"),
    ("zoll", "Zoll", r"(?:haupt)?zollamt|bundeszollverwaltung|^zoll$"),
    ("zollverein", "Stiftung Zollverein", r"stiftung zollverein|zeche zollverein"),
    ("zooduisburg", "Zoo Duisburg", r"zoo duisburg|duisburger zoo"),
    ("zurfaehre", "Zur Fähre Köln", r"(?:restaurant )?zur f(?:ä|ae|a )hre k(?:ö|oe)ln"),
    (
        "zurich",
        "Zurich",
        r"^zurich(?:$| gruppe| insurance| versicherung\w*| financial| deutsches| leben)",
    ),
    ("zwergkaninchen", "Anjas Zwergkaninchen", r"anja ?s zwergkaninchen(?:zucht)?"),
]
GENERIC_ICONS = [
    ("atm", "Geldautomat", r"geldautomat|^sb voerde voerde de$"),
    ("bakery", "Bäckerei", r"\w*b(?:ä|ae)ckerei"),
    ("doener", "Döner", r"d(?:ö|oe)ner(?:imbiss|haus)?"),
    ("drinks", "Getränkemarkt", r"getr(?:ä|ae)nke ?(?:super ?)?markt"),
    ("hardware", "Baumarkt", r"baumarkt"),
    ("imbiss", "Imbiss", r"imbiss"),
    ("insurance", "Versicherung", r"\w*versicherung(?:en)?"),
    ("parking", "Parkhaus", r"parkhaus|parkplatz|tiefgarage|^parken"),
    ("pharmacy", "Apotheke", r"\w*apotheke"),
    ("pool", "Schwimmbad", r"hallenbad|freibad|schwimmbad"),
    ("print", "Druckerei", r"powerprint|druckerei|copyshop"),
    ("spa", "Wellness", r"salzvital voerde|salzgrotte"),
    ("stadtwerke", "Stadtwerke", r"stadtwerke"),
    ("tobacconist", "Tabakgeschäft", r"tabakstube|tabakwaren|tabak lotto?"),
    ("vet", "Tierarzt", r"tierarzt(?:praxis)?|tierklinik|tier(?:ä|ae)rztl(?:iche)? klinik"),
    ("water", "Wasserversorgung", r"wasserversorgung|wasserwerk(?:e)?"),
    ("cityhall", "Rathaus", r"^rathaus|^b(?:ü|ue| )rgerb(?:ü|ue| )ro$"),
]
# Only use the transaction type when the payee has no logo of its own.
PURPOSE_ICONS = [
    ("pocketmoney", "Taschengeld", r"^taschengeld\b"),
    ("loan", "Darlehen", r"^(?:teilzahlung darlehen|darlehensrate)\b"),
    ("card", "Kartenzahlung", r"^(?:(?:visa )?debitkartenumsatz|girokartenumsatz)\b"),
]
LOGOS = {
    slug: dict(name=name, file=slug + ".png")
    for slug, name, *_ in [*BRANDS, *COMPANY_LOGOS, *GENERIC_ICONS, *PURPOSE_ICONS]
}
for slug, _, _ in [*GENERIC_ICONS, *PURPOSE_ICONS]:
    LOGOS[slug]["generic"] = True
# Separate selectable names can share an organization's artwork.
for slug, owner in {
    "familienkasse": "arbeitsagentur",
    "nispa": "sparkasse",
    "plushollum": "plusnl",
    "trinkgutarici": "trinkgut",
    "vbrheinlippe": "volksbank",
    "wasservoerde": "stadtwerkevoerde",
}.items():
    LOGOS[slug]["file"] = LOGOS[owner]["file"]


# Reuse existing logos for local stores without applying the brand's category or name.
STORE_ALIASES = [
    (
        "aldisud",
        r"^aldi$|^aldi se (?:u |und )?co kg(?:$| kurierweg 28 voerde"
        r"| bahnhofstr(?:asse)? 145 ?a(?:$| voerde))",
    ),
    ("edeka", r"^(?:1039|1083) stepper andr[eé] e ?k"),
    ("mcdonalds", r"^modo kg mogendorf$"),
]
COMPANY_PATTERNS = [
    (re.compile(rf"\b(?:{pattern})\b"), slug) for slug, *_, pattern in [*STORE_ALIASES, *COMPANY_LOGOS]
]
# Product artwork is more specific than the payee, even when only the purpose
# mentions it. Keep the existing merchant and budget category for direct debits.
PRODUCTS = {
    "adobe": "adobestock",
    "amazon": "amazonprime",
    "apple": "appletv",
    "lidl": "lidlconnect",
    "microsoft": "xbox",
}
COMPANY_REGEX = {slug: pattern for pattern, slug in COMPANY_PATTERNS}
ICON_PATTERNS = COMPANY_PATTERNS + [
    (re.compile(rf"\b(?:{pattern})\b"), slug) for slug, _, pattern in GENERIC_ICONS
]
PURPOSE_PATTERNS = {slug: re.compile(pattern) for slug, _, pattern in PURPOSE_ICONS}

CATEGORIES = [
    "Wohnen",
    "Lebensmittel",
    "Mobilität",
    "Freizeit",
    "Drogerie",
    "Gastronomie",
    "Telefon & Internet",
    "Energie",
    "Versicherungen",
    "Gesundheit",
    "Einkäufe",
    "Digitales",
    "Sonstiges",
    "Einkommen",
    "Umbuchung",
]


def normalize(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold()))


ALIASES = [
    (" " + normalize(term) + " ", slug, category)
    for slug, name, category, aliases in BRANDS
    for term in (name, *aliases)
]


PROCESSORS = {"paypal", "klarna"}


def extra_icon(name, patterns=ICON_PATTERNS):
    # Keep meaningful punctuation distinct from initials, dates and reference numbers.
    if "+" in name:
        name = re.sub(r"\b(disney|rtl|paramount)\s*\+", r"\1plus ", name, flags=re.I)
    party = normalize(name.replace("&", " und "))
    return next((slug for pattern, slug in patterns if pattern.search(party)), "")


def product_icon(slug, name, purpose):
    product = PRODUCTS.get(slug)
    if product:
        pattern = COMPANY_REGEX[product]
        if pattern.search(normalize(name)) or pattern.search(normalize(purpose)):
            return product
    return slug


def purpose_icon(purpose):
    details = normalize(purpose)
    return next((slug for slug, pattern in PURPOSE_PATTERNS.items() if pattern.match(details)), "")


def identify(name, purpose, cents, *, skip_processors=False):
    party = normalize(name)
    details = normalize(purpose)
    for source in (party, details):
        # Some bank exports drop the umlaut in "Zahlung über Lastschrift".
        if "uber" in source:
            source = re.sub(r"\buber (?=lastschrift\w*\b)", "ueber ", source)
        padded = f" {source} "
        for term, slug, category in ALIASES:
            if skip_processors and slug in PROCESSORS:
                continue
            if term in padded:
                return slug, category if cents < 0 else "Einkommen"
    if cents > 0:
        return "", "Einkommen"
    for pattern, category in (
        (
            r"miete|kaltmiete|warmmiete|wohnungsmiete|mietzahlung|hausverwaltung|hausgeld|"
            r"nebenkosten|nebenkostenabschlag|betriebskosten|wasserabschlag|wasserverband",
            "Wohnen",
        ),
        (
            r"strom|stromabschlag|stadtwerke|energie|gasabschlag|erdgas|fernwärme|heizkosten",
            "Energie",
        ),
        (r"versicherung|versicherungen|haftpflicht", "Versicherungen"),
        (r"aldi|supermarkt|bäckerei", "Lebensmittel"),
        (r"apotheke|medizin", "Gesundheit"),
        (r"tankstelle|deutschlandticket", "Mobilität"),
        (r"restaurant|café|pizzeria", "Gastronomie"),
    ):
        if re.search(r"\b(" + pattern + r")\b", party + " " + details):
            return "", category
    return "", ""


PAYPAL_SELLER = re.compile(
    r"\b(?:ihr(?:e)? (?:einkauf|zahlung) bei\b|(?:pay\s?pal|pp)\s*\*+|"
    r"zahlung (?:(?:über|uber|ueber) lastschrift )?an\b)\s*([^,;/\n]+)",
    re.I,
)


def paypal_merchant(name, purpose, cents):
    # Prefer an explicit merchant over a brand mentioned elsewhere on the statement.
    for text in (purpose, name):
        match = PAYPAL_SELLER.search(text)
        if not match:
            continue
        seller = match[1].strip(" .-*")
        key = normalize(seller)
        if (
            not 1 <= len(seller) <= 80
            or not any(c.isalpha() for c in key)
            or re.match(r"(?:pay ?pal|abbuchung|lastschrift|[üu]e?ber lastschrift|zahlung)\b", key)
        ):
            continue
        slug, category = identify(seller, "", cents, skip_processors=True)
        company = product_icon(slug, seller, "") or extra_icon(seller, COMPANY_PATTERNS)
        if company:
            return LOGOS[company]["name"], company, category
        return seller, extra_icon(seller) or "paypal", category

    # Other PayPal exports have only a reference and a description. Never use
    # the whole free-form description as a display name.
    slug, category = identify(name, purpose, cents, skip_processors=True)
    if not slug:
        description = re.sub(r"^(?:\d+/)?(?:PP\.\d+\.PP/)?\.\s*", "", purpose, flags=re.I)
        slug = extra_icon(description, COMPANY_PATTERNS)
    if slug:
        slug = product_icon(slug, name, purpose)
        return LOGOS[slug]["name"], slug, category
    return None


# A payment service may be the named counterparty for several different shops.
def automatic(name, purpose, cents):
    slug, category = identify(name, purpose, cents)
    if slug == "paypal":
        merchant = paypal_merchant(name, purpose, cents)
        if merchant:
            return merchant
    elif slug in PROCESSORS:
        shop, suggested = identify(name, purpose, cents, skip_processors=True)
        if shop:
            slug, category = shop, suggested
    if slug:
        return LOGOS[slug]["name"], product_icon(slug, name, purpose), category
    return name, extra_icon(name) or purpose_icon(purpose), category


def label(value, limit=80, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Bitte Text mit 1 bis {limit} Zeichen eingeben.")
    return value.strip()


def booking_note(value):
    return label(value, 1000, optional=True)


def number(value, lower=0, upper=10**12):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("Ungültiger Betrag oder Zahlenwert.")
    return value


def validate_logo(value):
    if not isinstance(value, str):
        raise ValueError("Ungültiges Logo.")
    if value in ("", "auto") or value in LOGOS:
        return value
    # Custom images are re-rendered into a small PNG by the browser.
    import base64
    import struct

    if value.startswith("data:image/png;base64,") and len(value) < 110000:
        raw = base64.b64decode(value.split(",", 1)[1], validate=True)
        if (
            len(raw) > 24
            and raw.startswith(b"\x89PNG\r\n\x1a\n")
            and max(struct.unpack(">II", raw[16:24])) <= 160
        ):
            return value
    raise ValueError("Bitte ein kleines PNG-Logo wählen.")


def validate_rule(fields):
    conditions = fields.get("conditions")
    if not isinstance(conditions, list) or not 1 <= len(conditions) <= 16:
        raise ValueError("Bitte 1 bis 16 Bedingungen angeben.")
    clean = []
    for c in conditions:
        if not isinstance(c, dict) or c.get("field") not in (
            "name",
            "exact",
            "shop",
            "purpose",
            "iban",
            "direction",
            "account",
            "min",
            "max",
        ):
            raise ValueError("Bedingung nicht erkannt.")
        field = c["field"]
        value = c.get("value")
        if field in ("min", "max"):
            value = number(value)
        else:
            value = label(value, 500 if field in ("exact", "shop") else 200)
            if not normalize(value):
                raise ValueError("Bitte einen Suchbegriff eingeben.")
        clean.append(dict(field=field, value=value, join="and" if c.get("join") == "and" else "or"))
    return dict(
        name=label(fields.get("name")),
        category=label(fields.get("category", ""), 40, optional=True),
        note=booking_note(fields.get("note", "")),
        logo=validate_logo(fields.get("logo", "auto")),
        conditions=clean,
        active=fields.get("active", True) is True,
    )


def test_condition(row, condition, detected_shop=None):
    field, val = condition["field"], condition["value"]
    if field == "direction":
        return row["cents"] != 0 and val == ("in" if row["cents"] > 0 else "out")
    if field == "account":
        return row["account"] == val
    if field == "min":
        return abs(row["cents"]) >= val
    if field == "max":
        return abs(row["cents"]) <= val
    if field == "iban":
        return row.get("peer", "") == val.replace(" ", "").upper()
    if field == "exact":
        return normalize(row["name"]) == normalize(val)
    if field == "shop":
        if detected_shop is None:  # Previewing a rule on the original bank record.
            detected_shop = automatic(row["name"], row["purpose"], row["cents"])[0]
        return normalize(detected_shop) == normalize(val)
    return normalize(val) in normalize(row[field])


def rule_matches(row, rule, detected_shop=None):
    # AND binds more tightly than OR, as in a sum of independent groups.
    result = True
    for i, condition in enumerate(rule["conditions"]):
        if not i or condition["join"] == "and":
            result = result and test_condition(row, condition, detected_shop)
        elif result:
            return True
        else:
            result = test_condition(row, condition, detected_shop)
    return result


def assignment_only(rule):
    # Existing vaults use categoryOnly for rules created from a booking.
    return rule.get("assignmentOnly") or rule.get("categoryOnly")


def interest_label(text):
    return bool(re.search(r"\b(?:soll|darlehens|kredit|belastungs)?zins(?:en|belastung|abschluss)?\b", normalize(text)))


def decorate(row, rules, own_ibans, *, loan_account=False):
    item = row.copy()
    shop, logo, category = automatic(item["name"], item["purpose"], item["cents"])
    detected_shop = shop
    processor_fallback = logo == "paypal" and shop != LOGOS["paypal"]["name"]
    if loan_account:
        item["loanAccount"] = True
        category = "Gutschrift" if item["cents"] > 0 else "Belastung" if item["cents"] < 0 else ""
        if item["cents"] < 0 and (item.get("interestHint") or interest_label(item["name"] + " " + item["purpose"])):
            category = "Zinsen"
    elif item.get("peer") in own_ibans:
        category = "Umbuchung"
    merchant_found = category_found = False
    for rule in rules:
        if merchant_found and category_found and not rule.get("note"):
            continue
        if not rule["active"] or not rule_matches(row, rule, detected_shop):
            continue
        # Notes have their own priority, independent of the category and merchant.
        if rule.get("note") and "noteRule" not in item:
            item["noteRule"] = rule["id"]
            item["autoNote" if "note" in row else "note"] = rule["note"]
        assignment = assignment_only(rule)
        if not category_found and (rule["category"] or not assignment):
            item.setdefault("rule", rule["id"])
            category = rule["category"] or category
            # A logo for a detected shop must not mask an existing category rule.
            category_found = bool(rule["category"]) or not any(
                c["field"] == "shop" for c in rule["conditions"]
            )
        if not merchant_found and not assignment:
            # A blanket PayPal rule with an automatic logo may still carry a
            # category or note. Keep the resolved seller for the booking row.
            if not (
                rule["logo"] == "auto"
                and normalize(rule["name"]) == "paypal"
                and re.search(r"\bpay ?pal\b", normalize(row["name"]))
            ):
                shop = rule["name"]
            if rule["logo"] != "auto":
                logo = rule["logo"]
                processor_fallback = False
            elif not logo or logo in PURPOSE_PATTERNS:
                logo = extra_icon(shop) or logo
            merchant_found = True
        if merchant_found and category_found and "noteRule" in item:
            break
    # Count the actual result after user rules, including historical rule versions.
    if not logo or LOGOS.get(logo, {}).get("generic") or processor_fallback:
        item["missingLogo"] = normalize(shop) or shop
        if detected_shop != shop:
            item["detectedShop"] = detected_shop
    item.update(shop=shop, logo=logo, manual="category" in row, category=row.get("category", category))
    item["manualNote"] = "note" in row
    item.setdefault("note", "")
    return item
