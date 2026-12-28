import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from uuid import UUID

from ea import names, raw
from ea.changeset import Changeset
from ea.sources.gb import members as commons
from ea.sources.gb import mnis, wikidata_links
from ea.store import connect

SOURCE = "identity"
VERSION = "3"
NEAR = 12 * 366
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
PARTIES = {
    "Colorado's Commonwealth Party, 1930": (
        "6a73b7d9-da80-5785-ac0b-c40a34ad2fc2",
        "d44b6311-7ffb-584b-9ad4-d6914fc29d74",
    ),
    "Colorado's Communist Party, 1924–1942": (
        "0654089f-dae7-503f-987d-71e42d5f7415",
        "5f9b364f-1fce-59ed-b556-e896f2a551a0",
    ),
    "Colorado's Concerns of People Party, 1984–2004": (
        "01a13d06-0e48-761d-8c22-86f2e7e7ea1f",
        "01a13afb-20b0-740c-bd6d-a52e6a8abb52",
    ),
    "Colorado's Farmer-Labor Party, 1920–1932": (
        "784658bc-a316-56a8-bc3c-aa8b949293c3",
        "4be8b07b-af60-57da-afea-1edfc1a00d4e",
    ),
    "Colorado's Independent American Party, 1970": (
        "dcbf5473-de91-50f9-b686-94aab7471796",
        "01a13afb-20b0-740c-bd6d-a53165e39f64",
    ),
    "Colorado's Liberal Party, 1916–1930": (
        "bbc9b07e-bcf8-58a1-8e03-b397ea5a0446",
        "8a77f70c-5c7e-5b47-8e15-df4e2d65bc65",
    ),
    "Colorado's National Statesman Party, 1978": (
        "fa5309a5-be7e-5600-b29f-d5a835a3a010",
        "1453d00e-b831-572e-9b24-b64c604ccd03",
    ),
    "Colorado's National Union Party, 1936": (
        "9b31ab84-1466-574e-a751-810a6a4e9665",
        "ac2dd28b-71f0-51aa-8b20-481bebf58282",
    ),
    "Colorado's New Hispano Party, 1966": (
        "6d16d91c-4e9e-5bc2-aff8-6d4b8a20a8ef",
        "2eb17c29-f482-5770-89e4-328bf42c0ab3",
    ),
    "Colorado's La Raza Unida Party, 1970–1976": (
        "fe633eda-81eb-5f21-8db1-a2ae79e829b2",
        "9b96b5d1-621b-5b48-88ef-2ad5e7267d11",
        "33db7e99-c2d5-594b-a4c8-c1babcc3f90e",
    ),
    "Colorado's Socialist Party, 1910–1954": (
        "a3b2a511-c401-52f1-ab00-d4836a2ece55",
        "d1bc74f5-b397-5683-983b-aa71e5a968c2",
    ),
    "Colorado's Socialist Labor Party, 1910–1962": (
        "d3330fdc-94ee-5ba2-bc03-97303e52b18a",
        "8f73747d-d2fe-597e-948c-eaf984f42f6a",
    ),
    "Colorado's Statesman Party, 1980": (
        "4ea39368-6f1c-5e73-9457-d1fc6bd78d05",
        "50f3b208-c843-527f-8d94-9b4fea0ba075",
    ),
    "Connecticut's George Wallace Party, 1974–1976": (
        "f995b65e-9109-5892-b841-af4954026d38",
        "97b81568-8286-5d0f-8395-1d1246cc9468",
    ),
    "Connecticut's Socialist Party, 1902–1958": (
        "37a7f419-d544-5639-8f07-5d8ecb470398",
        "bae82bde-46dd-5a90-9809-45871a794fd1",
    ),
    "Delaware's American Party, 1970–1986": (
        "01a13d06-0e49-7148-b8b7-0f226c6672d6",
        "9ec92b59-f1ca-5d2e-b8ac-58ce9265d92d",
    ),
    "New York's Peace and Freedom Party, 1966–2024": (
        "1d1a4253-9460-5954-9c80-73e324ba531b",
        "9e0ae2c2-bb58-5025-b3dc-0443e0cdcdd6",
    ),
    "New York's Socialist Labor Party, 1920–1980": (
        "43392e40-d80a-541a-8d4b-9527dfa612cc",
        "e30d5afc-f2ae-5473-b5b8-622c7f2c09e0",
    ),
    "Rhode Island's Peace and Freedom Party, 1970": (
        "252002e9-9af6-5664-a163-7555d61fb8ff",
        "3ed7f2a6-3330-5bae-8408-8affda0f7fc1",
    ),
    "Washington's Peace and Freedom Party, 1966–1968": (
        "830e6219-06ac-5294-aee1-12dbb33083c2",
        "9add6fbe-426e-58df-a5e0-a02d81ed4be7",
    ),
    "Washington's Workers Party of America, 1922–1928": (
        "34bedb9b-7648-5c45-bcc2-b715e74896da",
        "89699ab9-3b06-59cb-8c76-34c897df4079",
    ),
    "Washington's Human Rights Party, 2014–2018": (
        "01a13c42-ee25-76a4-818e-73233326c6fe",
        "01a13c42-ee25-76a4-818e-7335278d98a4",
    ),
    "Wisconsin's Conservative Party, 1968–2000": (
        "c068e259-69d5-54dc-ac8c-a30cd1d84178",
        "e13710af-eecc-5bd4-8f33-fce2aa3ebdee",
    ),
    "Texas's La Raza Unida Party, 1972–1978": (
        "89071ad5-2531-5a81-8dd9-e2d3b75b2bcc",
        "c46e7602-9cd3-5310-8e69-baf380b96868",
        "c7ca1346-d7c8-5142-a33f-00057ca0d204",
    ),
    "New Mexico's La Raza Unida Party, 1976–1982": (
        "6add521b-d73e-59fb-84ea-549247482abd",
        "fc5eb5d4-40d3-5d48-ac40-f08bbb49c75a",
    ),
    "California's Peace and Freedom Party, 1968–2022": (
        "01a13afb-20b0-740c-bd6d-a525349071c9",
        "01a13d06-0e48-761d-8c22-86ebd8eb40c3",
    ),
    "Puerto Rico's New Progressive Party, 1988–2024": (
        "01a13afb-20b1-714a-a374-9742fb668fc3",
        "01a13d06-0e4a-70ac-9628-9d2e0c5a977e",
    ),
    "Puerto Rico's Popular Democratic Party, 1992–2024": (
        "01a13afb-20b1-714a-a374-97448cea3784",
        "01a13d06-0e4a-70ac-9628-9d2fe1550ed1",
    ),
    "Puerto Rico's Independence Party, 1992–2024": (
        "01a13afb-20b1-714a-a374-97436bc4715d",
        "01a13d06-0e4a-70ac-9628-9d31fb7c8a7c",
    ),
    "Virginia's Socialist Party, 1900–1949": (
        "1cf3d06b-c63f-5e1f-8541-d19e1d1568b2",
        "dd1f834d-5292-580e-bcf4-316629e08948",
    ),
    "Minnesota's National Party, 1918": (
        "9c3de61d-c4df-5d37-a21c-1ba3f722474d",
        "c81fd68a-174f-5617-a955-c317d0fd67c7",
    ),
    "Montana's National Party, 1918": ("18f5ba62-f4ea-590f-8dca-a5d6976fa972", "bf15d6a7-643d-5720-99d8-921981a03f71"),
    "Church of the Militant Elvis Party, 2001–2019": (
        "b517c147-266b-5eba-b997-4b6f6de81f19",
        "412743ed-b36a-5909-a462-0b5cdd163dc3",
    ),
    "English National Party, 1974–1979": (
        "1c06bc7e-5b67-51ec-95f3-f4110b32664e",
        "cf5953ef-3fd9-5158-8e74-b5631824f0a9",
    ),
    "Raving Loony Green Giant Party, 1992": (
        "3dcb5389-21c2-5c47-9eaf-7fb8069fd235",
        "f3e4323f-ba5b-5cb5-9bf9-211017bd8cbb",
    ),
    "Socialist Equality Party, 1997–2024": (
        "0173f891-401a-53f5-83c8-16c9680116cc",
        "b7202e7d-975f-522e-9fb6-0b702e67702f",
    ),
    "United Country Party, 1979": ("61f32858-6c1d-505a-a44b-6a3892cd0691", "693e8635-419a-5630-8278-eeccb8410cd3"),
    "United Democratic Party, October 1974": (
        "660f1bd3-ffae-58c7-90eb-de1f2995d6f1",
        "7f9bc066-497d-50c2-9431-c753fd45a8d1",
    ),
    "Coalition Labour, 1918, in ParlGov and Umit": (
        "916e1c91-21d2-5d81-a2fa-75b0001ffce7",
        "49d5173d-bed6-5032-a935-5fa6da7b6a4f",
    ),
    "Canada's Liberal-Labour candidates, 1926–1968": (
        "01a13fb9-5ed7-71fc-acca-7e45df10bcc6",
        "01a13fb9-5ed7-71fc-acca-7e4ad5d5d1ec",
    ),
    "Republican Party of Canada, 1964–1971": (
        "01a13fb9-5ed8-727d-a580-0593f27ddb58",
        "01a13fb9-5ed8-727d-a580-059acefcd61e",
    ),
    "Gesamtdeutsche Partei, 1961 and 1969 (printed GPD in 1969)": (
        "82a4ab1b-17e3-50a9-8b0c-99cc31525c08",
        "18c52535-0f3f-54ed-93f8-0b79a0a03ad4",
    ),
    "Unione Sudamericana Emigrati Italiani, 2006–2018": (
        "6bf66be8-b947-5ab5-9455-21ef9c57ec23",
        "a973ef8e-c9b3-54df-83cf-80c20cfc21cb",
    ),
}
PEOPLE = {
    "Pat Brown, attorney general and governor of California": (
        ("wikidata", "Q724121"),
        ("us.ca_statewide.person", "CA:edmund-g-pat-brown"),
    ),
    "Jerry Brown, governor of California 1975-1983 and 2011-2019": (
        ("wikidata", "Q152451"),
        ("us.algara.person", "CA:edmund-g-brown-jr"),
        ("fec.candidate", "S2CA00088"),
        ("us.ca_sov_xls.person", "CA:jerry-brown"),
    ),
    "Adlai Stevenson I, vice president and 1908 nominee for governor of Illinois": (
        ("bioguide", "S000889"),
        ("us.algara.person", "IL:adlai-e-stevenson"),
    ),
    "Adlai Stevenson III, senator and 1982 nominee for governor of Illinois": (
        ("bioguide", "S000890"),
        ("us.algara.person", "IL:adlai-e-iii-stevenson"),
    ),
    "Joe Manchin, West Virginia legislator 1982-1996, secretary of state, governor, and senator": (
        ("bioguide", "M001183"),
        ("us.klarner.person", "249698"),
        ("us.algara.person", "WV:joe-iii-manchin"),
        ("us.wv_hist.person", "WV:joe-manchin-iii"),
    ),
    "A. James Manchin, West Virginia treasurer and delegate 1998-2002": (
        ("wikidata", "Q4647998"),
        ("us.klarner.person", "255863"),
    ),
    "Bill Walker, governor of Alaska 2014-2018": (
        ("wikidata", "Q18159074"),
        ("us.cage.person", "AK:william-m-bill-walker"),
    ),
    "Mark Dayton, senator and governor of Minnesota": (
        ("bioguide", "D000596"),
        ("fec.candidate", "S2MN00027"),
        ("us.algara.person", "MN:mark-dayton"),
    ),
    "Kimberly Yee, Arizona legislator 2011-2019 and treasurer": (
        ("us.klarner.person", "295403"),
        ("us.medsl_statewide.person", "AZ:kimberly-yee"),
    ),
    "Sandra Kennedy, Arizona legislator 1987-1999 and corporation commissioner": (
        ("us.klarner.person", "10465"),
        ("us.medsl_statewide.person", "AZ:sandra-kennedy"),
    ),
    "Aaron Ogden, with the record of U.S. House election in New Jersey's at-large congressional district": (
        ("wikidata", "Q302436"),
        ("us.thea.person", "NJ:aaron-ogden"),
    ),
    "Alan Dupree Wheat, with the record of U.S. House election in Missouri's 5th congressional district": (
        ("wikidata", "Q548596"),
        ("fec.candidate", "H2MO05139"),
    ),
    "Ben Erdreich, with the record of U.S. House election in Alabama's 6th congressional district": (
        ("wikidata", "Q816481"),
        ("fec.candidate", "H2AL06019"),
    ),
    "Bernard Cazeneuve, with the record of e, constituency 5, first round": (
        ("wikidata", "Q560890"),
        ("fr.cdsp.person", "50:CAZENEUVE:BERNARD"),
    ),
    "L. William Paxon, with the record of U.S. House election in New York's 31st congressional district": (
        ("wikidata", "Q3639996"),
        ("fec.candidate", "H8NY31012"),
    ),
    "William Blaine Richardson, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q311782"),
        ("fec.candidate", "P80003411"),
    ),
    "Bob Barr, with the record of presidential election in Alabama": (
        ("wikidata", "Q540544"),
        ("fec.candidate", "P80005580"),
    ),
    "Carol Moseley Braun, with the record of District of Columbia Democratic presidential primary": (
        ("wikidata", "Q289396"),
        ("fec.candidate", "P40002552"),
    ),
    "Charles H. Pond, with the record of Connecticut Comptroller election": (
        ("wikidata", "Q885605"),
        ("us.statewide.person", "CT:38163"),
    ),
    "Chester Greenough Atkins, with the record of Massachusetts House of Representatives election, Thirty-Third Middlesex": (
        ("wikidata", "Q1070716"),
        ("us.klarner.person", "83339"),
    ),
    "Chris Chocola, with the record of U.S. House Republican primary in Indiana's 3rd congressional district": (
        ("wikidata", "Q980183"),
        ("fec.candidate", "H2IN03111"),
    ),
    "Chris Christie, with the record of New Hampshire Democratic presidential primary": (
        ("wikidata", "Q63879"),
        ("fec.candidate", "P60008521"),
    ),
    "Chuck Morse, with the record of New Hampshire House of Representatives election, Rockingham 28": (
        ("wikidata", "Q16193758"),
        ("us.klarner.person", "142718"),
    ),
    "Clyde Cecil Holloway, with the record of U.S. House election in Louisiana's 8th congressional district": (
        ("wikidata", "Q735333"),
        ("fec.candidate", "H0LA08017"),
    ),
    "Craig Anthony Washington, with the record of Texas House of Representatives Democratic primary, District 86": (
        ("wikidata", "Q1138504"),
        ("us.klarner.person", "219987"),
    ),
    "Dan Frisa, with the record of U.S. House Republican primary in New York's 4th congressional district": (
        ("wikidata", "Q723209"),
        ("fec.candidate", "H2NY04079"),
    ),
    "David Lloyd George, with the record of general election in Caernarvon Boroughs": (
        ("wikidata", "Q134982"),
        ("gb.umit.person", "wls-caernarvon-boroughs:george-david-lloyd"),
    ),
    "David Ray Nagle, with the record of U.S. House election in Iowa's 3rd congressional district": (
        ("wikidata", "Q1176239"),
        ("fec.candidate", "H2IA03028"),
    ),
    "Deval Patrick, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q11100"),
        ("fec.candidate", "P00014407"),
    ),
    "Donald DiFrancesco, with the record of New Jersey General Assembly election, District 22": (
        ("wikidata", "Q889620"),
        ("us.klarner.person", "155554"),
    ),
    "Earl Ray Tomblin, with the record of West Virginia House of Delegates Democratic primary, District 16": (
        ("wikidata", "Q888517"),
        ("us.klarner.person", "250290"),
    ),
    "Floyd Harold Flake, with the record of U.S. House election in New York's 6th congressional district": (
        ("wikidata", "Q3510629"),
        ("fec.candidate", "H6NY06067"),
    ),
    "Francis Gillette, with the record of Connecticut gubernatorial election": (
        ("wikidata", "Q1441508"),
        ("us.elstats_gov.person", "CT:francis-gillette"),
    ),
    "François Bayrou, with the record of ées-Atlantiques, constituency 2, first round": (
        ("wikidata", "Q12963"),
        ("fr.cdsp.person", "64:BAYROU:FRANCOIS"),
    ),
    "Francis Xavier McCloskey, with the record of U.S. House election in Indiana's 8th congressional district": (
        ("wikidata", "Q1443758"),
        ("fec.candidate", "H2IN08029"),
    ),
    "Frank Mariano Tejeda, with the record of Texas House of Representatives Democratic primary, District 57-2": (
        ("wikidata", "Q737918"),
        ("us.klarner.person", "220190"),
    ),
    "Gary E. Johnson, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q352123"),
        ("fec.candidate", "P20002671"),
    ),
    "George Joseph Hochbrueckner, with the record of U.S. House election in New York's 1st congressional district": (
        ("wikidata", "Q82423"),
        ("fec.candidate", "H4NY01030"),
    ),
    "Giorgia Meloni, with the record of er of Deputies, Lazio 2 - U07 (Latina)": (
        ("wikidata", "Q451791"),
        ("it.camera.persona", "302103"),
    ),
    "Glenn Poshard, with the record of U.S. House election in Illinois's 22nd congressional district": (
        ("wikidata", "Q3108818"),
        ("fec.candidate", "H8IL22094"),
    ),
    "Gordon Brown, with the record of general election in Edinburgh South": (
        ("wikidata", "Q10648"),
        ("mnis", "591"),
    ),
    "Gregory H. Laughlin, with the record of U.S. House election in Texas's 14th congressional district": (
        ("wikidata", "Q1544943"),
        ("fec.candidate", "H6TX14033"),
    ),
    "Harley Orrin Staggers Jr., with the record of U.S. House election in West Virginia's 2nd congressional district": (
        ("wikidata", "Q1585518"),
        ("fec.candidate", "H2WV02019"),
    ),
    "Harris W. Fawell, with the record of U.S. House election in Illinois's 13th congressional district": (
        ("wikidata", "Q5665116"),
        ("fec.candidate", "H4IL13043"),
    ),
    "Helen Delich Bentley, with the record of U.S. House election in Maryland's 2nd congressional district": (
        ("wikidata", "Q868577"),
        ("fec.candidate", "H0MD02057"),
    ),
    "Howard Dean, with the record of District of Columbia Democratic presidential primary": (
        ("wikidata", "Q337470"),
        ("fec.candidate", "P40002214"),
    ),
    "James Roy Rowland Jr., with the record of Georgia House of Representatives Democratic primary, District 119": (
        ("wikidata", "Q1676390"),
        ("us.klarner.person", "39904"),
    ),
    "Jack Dalrymple, with the record of North Dakota House of Representatives election, District 22": (
        ("wikidata", "Q770393"),
        ("us.klarner.person", "138727"),
    ),
    "Jacques Chirac, with the record of French presidential election, first round": (
        ("wikidata", "Q2105"),
        ("fr.cdsp.person", "president:jacques-chirac"),
    ),
    "James Hubert Bilbray, with the record of U.S. House election in Nevada's at-large congressional district": (
        ("wikidata", "Q285366"),
        ("fec.candidate", "H6NV01042"),
    ),
    "Jan Brewer, with the record of Arizona House of Representatives election, District 19": (
        ("wikidata", "Q236941"),
        ("us.klarner.person", "10296"),
    ),
    "Jan Meyers, with the record of U.S. House election in Kansas's 3rd congressional district": (
        ("wikidata", "Q372424"),
        ("fec.candidate", "H4KS03014"),
    ),
    "Jane Dee Hull, with the record of Arizona House of Representatives election, District 19": (
        ("wikidata", "Q264297"),
        ("us.klarner.person", "11508"),
    ),
    "Jean-Marc Ayrault, with the record of -Atlantique, constituency 3, first round": (
        ("wikidata", "Q7711"),
        ("fr.cdsp.person", "44:AYRAULT:JEAN MARC"),
    ),
    "Jeb E. Bradley, with the record of U.S. House Democratic primary in New Hampshire's 1st congressional district": (
        ("wikidata", "Q1686078"),
        ("fec.candidate", "H2NH01130"),
    ),
    "Jeb Bush, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q221997"),
        ("fec.candidate", "P60008059"),
    ),
    "Jill Lynette Long Thompson, with the record of U.S. Senate election in Indiana": (
        ("wikidata", "Q514523"),
        ("fec.candidate", "H6IN05026"),
    ),
    "Jim Chapman, with the record of U.S. House election in Texas's 1st congressional district": (
        ("wikidata", "Q1385199"),
        ("fec.candidate", "H6TX01055"),
    ),
    "James Ross Lightfoot, with the record of U.S. House election in Iowa's 5th congressional district": (
        ("wikidata", "Q1271006"),
        ("fec.candidate", "H4IA05078"),
    ),
    "James Charles Slattery, with the record of U.S. House election in Kansas's 2nd congressional district": (
        ("wikidata", "Q1689219"),
        ("fec.candidate", "H2KS02010"),
    ),
    "John Bidwell, with the record of presidential election in Alabama": (
        ("wikidata", "Q1699334"),
        ("us.wikipedia.person", "john-bidwell"),
    ),
    "John George Schmitz, with the record of presidential election in Alabama": (
        ("wikidata", "Q1700152"),
        ("us.wikipedia.person", "john-schmitz"),
    ),
    "John Major, with the record of ary 1974 general election in St Pancras North": (
        ("wikidata", "Q9559"),
        ("mnis", "119"),
    ),
    "John Parker Hale, with the record of presidential election in California": (
        ("wikidata", "Q716927"),
        ("us.wikipedia.person", "john-hale"),
    ),
    "Jon D. Fox, with the record of U.S. House election in Pennsylvania's 13th congressional district": (
        ("wikidata", "Q6270560"),
        ("fec.candidate", "H2PA13052"),
    ),
    "Joseph Patrick Kennedy II, with the record of U.S. House election in Massachusetts's 8th congressional district": (
        ("wikidata", "Q1386420"),
        ("fec.candidate", "H6MA08141"),
    ),
    "Joseph Paul Kolter, with the record of Pennsylvania House of Representatives election, District 14": (
        ("wikidata", "Q6286018"),
        ("us.klarner.person", "194886"),
    ),
    "Larry LaRocco, with the record of U.S. House election in Idaho's 1st congressional district": (
        ("wikidata", "Q446691"),
        ("fec.candidate", "H2ID01010"),
    ),
    "Larry Rhoden, with the record of South Dakota House of Representatives election, District 29": (
        ("wikidata", "Q16193325"),
        ("us.klarner.person", "211968"),
    ),
    "Laurent Fabius, with the record of -Maritime, constituency 4, first round": (
        ("wikidata", "Q217070"),
        ("fr.cdsp.person", "76:FABIUS:LAURENT"),
    ),
    "Manuel Valls, with the record of ne, constituency 1, first round": (
        ("wikidata", "Q10287"),
        ("fr.cdsp.person", "91:VALLS:MANUEL"),
    ),
    "Mark R. Kennedy, with the record of U.S. House Republican primary in Minnesota's 2nd congressional district": (
        ("wikidata", "Q1900180"),
        ("fec.candidate", "H0MN02035"),
    ),
    "Mark W. Neumann, with the record of U.S. House election in Wisconsin's 1st congressional district": (
        ("wikidata", "Q1900315"),
        ("fec.candidate", "H0WI03118"),
    ),
    "Melissa A. Hart, with the record of U.S. House Republican primary in Pennsylvania's 4th congressional district": (
        ("wikidata", "Q3854236"),
        ("fec.candidate", "H0PA04154"),
    ),
    "Albert Michael Espy, with the record of U.S. House election in Mississippi's 2nd congressional district": (
        ("wikidata", "Q1400332"),
        ("fec.candidate", "H6MS02014"),
    ),
    "Mike Huckabee, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q158813"),
        ("fec.candidate", "P80003478"),
    ),
    "Michael E. Sodrel, with the record of U.S. House Republican primary in Indiana's 9th congressional district": (
        ("wikidata", "Q1933523"),
        ("fec.candidate", "H2IN09084"),
    ),
    "Newton Leroy Gingrich, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q182788"),
        ("fec.candidate", "P60003654"),
    ),
    "Nikki R. Haley, with the record of Iowa Republican caucuses": (
        ("wikidata", "Q11668"),
        ("fec.candidate", "P40010977"),
    ),
    "Peter Gerard Torkildsen, with the record of U.S. House election in Massachusetts's 6th congressional district": (
        ("wikidata", "Q1605716"),
        ("fec.candidate", "H2MA06045"),
    ),
    "Peter William Barca, with the record of Wisconsin State Assembly election, District 64": (
        ("wikidata", "Q2078827"),
        ("us.klarner.person", "247879"),
    ),
    "Richard Henry Lehman, with the record of U.S. House election in California's 18th congressional district": (
        ("wikidata", "Q1424689"),
        ("fec.candidate", "H2CA18015"),
    ),
    "Richard Howard Stallings, with the record of U.S. House election in Idaho's 2nd congressional district": (
        ("wikidata", "Q2149678"),
        ("fec.candidate", "H2ID02018"),
    ),
    "Rick Perry, with the record of New Hampshire Republican presidential primary": (
        ("wikidata", "Q215057"),
        ("fec.candidate", "P20003281"),
    ),
    "Henry Scott Baesler, with the record of U.S. House election in Kentucky's 6th congressional district": (
        ("wikidata", "Q2261433"),
        ("fec.candidate", "H2KY06076"),
    ),
    "Stanley Baldwin, with the record of ry 1910 general election in Bewdley": (
        ("wikidata", "Q166635"),
        ("gb.umit.person", "eng-bewdley:baldwin-stanley"),
    ),
    "Steven Harvey Schiff, with the record of U.S. House election in New Mexico's 1st congressional district": (
        ("wikidata", "Q71766"),
        ("fec.candidate", "H8NM01075"),
    ),
    "Susan Molinari, with the record of U.S. House election in New York's 14th congressional district": (
        ("wikidata", "Q3978229"),
        ("fec.candidate", "H0NY14098"),
    ),
    "Sylvester Turner, with the record of Texas House of Representatives Democratic primary, District 139": (
        ("wikidata", "Q16751186"),
        ("us.klarner.person", "222192"),
    ),
    "Theresa May, with the record of general election in North West Durham": (
        ("wikidata", "Q264766"),
        ("mnis", "8"),
    ),
    "Thomas J. Manton, with the record of U.S. House election in New York's 9th congressional district": (
        ("wikidata", "Q7791100"),
        ("fec.candidate", "H8NY09059"),
    ),
    "Victor O. Frazer, with the record of U.S. House election in United States Virgin Islands's at-large congressional district": (
        ("wikidata", "Q2522517"),
        ("fec.candidate", "H2VI00033"),
    ),
    "Wayne Mixson, with the record of Florida House of Representatives election, District 10, Post 2": (
        ("wikidata", "Q731599"),
        ("us.klarner.person", "30425"),
    ),
    "Scotty Baesler, mayor of Lexington 1982-1993 and Kentucky representative": (
        ("bioguide", "B000028"),
        ("us.alged.person", "15539"),
    ),
    "Robin Wonsley, Minneapolis Ward 2 council member from 2021, elected as Robin Wonsley Worlobah": (
        ("us.mpls_evs.person", "robin-wonsley"),
        ("us.alged.person", "24125"),
    ),
    "Jeff Jackson, North Carolina senator 2014-2022, representative 2023-2024, and attorney general": (
        ("wikidata", "Q17183308"),
        ("us.klarner.person", "331143"),
        ("us.medsl_statewide.person", "NC:jeff-jackson"),
    ),
    "Nikki Haley, South Carolina representative 2005-2011, governor, and UN ambassador": (
        ("wikidata", "Q11668"),
        ("us.klarner.person", "268153"),
    ),
    "Bernie Sanders, Liberty Union candidate for senator in 1974 and governor in 1976, independent in 1986": (
        ("wikidata", "Q359442"),
        ("us.clerk.person", "VT:bernard-sanders"),
        ("us.elstats_gov.person", "VT:bernard-sanders"),
    ),
    "Kamala Harris, San Francisco district attorney elected in 2003 and 2007": (
        ("wikidata", "Q10853588"),
        ("us.alged.person", "61715"),
    ),
    "Friedrich Merz, Wikidata record and race records 2025-2025": (
        ("de.bundeswahlleiterin.person", "2025:Merz:Joachim-Friedrich Martin Josef:1955"),
        ("wikidata", "Q566257"),
    ),
    "Massimo D'Alema, Wikidata record and race records 1994-2001": (
        ("it.interno.person", "D'ALEMA:MASSIMO:1949-04-20"),
        ("wikidata", "Q47602"),
    ),
    "Enrico Letta, Wikidata record and race records 1994-2022": (
        ("it.camera.persona", "300127"),
        ("wikidata", "Q674957"),
    ),
    "Édouard Philippe, Wikidata record and race records 2002-2012": (
        ("fr.cdsp.person", "76:PHILIPPE:EDOUARD"),
        ("wikidata", "Q3579995"),
    ),
    "Michel Rocard, Wikidata record and race records 1969-1993": (
        ("fr.cdsp.person", "78:ROCARD:MICHEL"),
        ("wikidata", "Q12946"),
        ("fr.legislatives_1986.person", "78:michel-rocard"),
        ("fr.cdsp.person", "president:michel-rocard"),
    ),
    "Gabriel Attal, Wikidata record and race records 2017-2024": (
        ("fr.cdsp.person", "92:ATTAL:GABRIEL"),
        ("wikidata", "Q30339350"),
    ),
    "Édouard Balladur, Wikidata record and race records 1988-2002": (
        ("fr.cdsp.person", "75:BALLADUR:EDOUARD"),
        ("wikidata", "Q12959"),
        ("fr.cdsp.person", "president:edouard-balladur"),
    ),
    "Justin Trudeau, Wikidata record and race records 2008-2021": (
        ("ca.elections.person", "2013:24055:justin trudeau"),
        ("wikidata", "Q3099714"),
    ),
    "Mark Carney, Wikidata record and race records 2025-2025": (
        ("ca.elections.person", "2023:35067:mark carney"),
        ("wikidata", "Q192533"),
    ),
    "Élisabeth Borne, Wikidata record and race records 2022-2024": (
        ("fr.cdsp.person", "14:BORNE:ELISABETH"),
        ("wikidata", "Q20020731"),
    ),
    "Rishi Sunak, Wikidata record and race records 2015-2024": (
        ("mnis", "4483"),
        ("wikidata", "Q20055561"),
    ),
    "François Fillon, Wikidata record and race records 1986-2017": (
        ("fr.cdsp.person", "72:FILLON:FRANCOIS"),
        ("wikidata", "Q101410"),
        ("fr.cdsp.person", "75:FILLON:FRANCOIS"),
        ("fr.cdsp.person", "president:francois-fillon"),
        ("fr.legislatives_1986.person", "72:francois-fillon"),
    ),
    "Olaf Scholz, Wikidata record and race records 2025-2025": (
        ("de.bundeswahlleiterin.person", "2025:Scholz:Olaf:1958"),
        ("wikidata", "Q61053"),
    ),
    "Lamberto Dini, Wikidata record and race records 1996-1996": (
        ("it.storico.person", "TOSCANA - Firenze 2:DINI:LAMBERTO"),
        ("wikidata", "Q208100"),
    ),
    "Harold E. Sears, Sullivan County commissioner candidate 1976, printed Harold Harold E. Sears in the primary": (
        ("us.elstats_local.person", "NH:43416"),
        ("us.elstats_local.person", "NH:43398"),
    ),
    "Eleanor M. Quinn, Hillsborough County commissioner candidate 1974, printed Eleanor Eleanor M. M. Quinn in the Republican primary": (
        ("us.elstats_local.person", "NH:43523"),
        ("us.elstats_local.person", "NH:43482"),
    ),
    "James Callaghan, Wikidata record and race records 1966-1983": (
        ("mnis", "3326"),
        ("wikidata", "Q9576"),
    ),
    "Raymond Barre, Wikidata record and race records 1986-1997": (
        ("fr.cdsp.person", "69:BARRE:RAYMOND"),
        ("wikidata", "Q12957"),
        ("fr.legislatives_1986.person", "69:raymond-barre"),
        ("fr.cdsp.person", "president:raymond-barre"),
    ),
    "Giuseppe Conte, Wikidata record and race records 2022-2022": (
        ("it.camera.persona", "307926"),
        ("wikidata", "Q53844829"),
    ),
    "Édith Cresson, Wikidata record and race records 1986-1988": (
        ("fr.cdsp.person", "86:CRESSON:EDITH"),
        ("wikidata", "Q230861"),
        ("fr.legislatives_1986.person", "86:edith-cresson"),
    ),
    "Silvio Berlusconi, Wikidata record and race records 1994-2001": (
        ("it.interno.person", "BERLUSCONI:SILVIO:1936-09-29"),
        ("wikidata", "Q11860"),
    ),
    "Lionel Jospin, Wikidata record and race records 1986-2002": (
        ("fr.cdsp.person", "31:JOSPIN:LIONEL"),
        ("wikidata", "Q187099"),
        ("fr.legislatives_1986.person", "75:lionel-jospin"),
        ("fr.cdsp.person", "president:lionel-jospin"),
    ),
    "Nicola Sturgeon, First Minister of Scotland, and her 1992 and 1997 Westminster candidacies": (
        ("wikidata", "Q467112"),
        ("gb.umit.person", "sct-glasgow-shettleston:sturgeon-nicola"),
        ("gb.umit.person", "sct-glasgow-govan:sturgeon-nicola"),
    ),
    "Edwin Poots, MLA for Lagan Valley 1998-2022 and Belfast South from 2022": (
        ("gb.umit.person", "nir-lagan-valley:poots-edwin"),
        ("gb.ni_assembly.person", "2022-05-05:ni-assembly:belfast-south:12"),
    ),
    "Michelle O'Neill, Dungannon councillor for Torrent from 2005 and MLA for Mid Ulster from 2007": (
        ("gb.ni_assembly.person", "2007-03-07:ni-assembly:mid-ulster:12"),
        ("gb.ni_council.person", "2005-05-05:local:DUN/torrent:8"),
    ),
    "Arlene Foster, Fermanagh councillor for Enniskillen from 2005 and MLA for Fermanagh and South Tyrone from 2003": (
        ("gb.ni_assembly.person", "2003-11-26:ni-assembly:fermanagh-and-south-tyrone:4"),
        ("gb.ni_council.person", "2005-05-05:local:FER/enniskillen:6"),
    ),
    "Nicol Stephen, MP for Kincardine and Deeside 1991-1992 and MSP for Aberdeen South 1999-2011": (
        ("mnis", "4239"),
        ("gb.scottish_parliament.person", "nicol-stephen"),
    ),
    "Count Binface, London mayoral candidate 2021-2024 and parliamentary candidate from 2017": (
        ("gb.london.person", "Count Binface"),
        ("gb.umit.person", "eng-uxbridge-and-south-ruislip:binface-count"),
        ("gb.umit.person", "eng-richmond-and-northallerton:binface-count"),
        ("gb.byelections.person", "2023-07-20:eng-uxbridge-and-south-ruislip:count-binface"),
        ("gb.byelections.person", "2026-06-18:eng-makerfield:count-binface"),
        ("gb.byelections.person", "2026-08-13:eng-clacton:count-binface"),
    ),
    "Siân Berry, London Assembly member from 2016, Camden councillor, and MP for Brighton Pavilion from 2024": (
        ("mnis", "5314"),
        ("gb.dc_local.person", "34835"),
    ),
    "Gale Brewer, New York City Council member 2002-2013 and from 2022, and Manhattan Borough President 2014-2021": (
        ("us.alged.person", "34967"),
        ("us.nyc_general.person", "2017-11-07:new-york-city:borough-president-manhattan:gale-a-brewer"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-6:gale-a-brewer"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-6:gale-a-brewer"),
    ),
    "Mark Levine, New York City Council member 2014-2021, Manhattan Borough President 2022-2025, and Comptroller": (
        ("us.alged.person", "35254"),
        ("us.nyc_boe.person", "mark-d-levine"),
    ),
    "Sheila Jackson Lee, Houston City Council member 1990-1994, US Representative 1995-2024, and 2023 mayoral candidate": (
        ("bioguide", "J000032"),
        ("us.alged.person", "50841"),
        ("us.wikipedia_mayors.person", "TX:4835000:sheila-jackson-lee"),
    ),
    "Nithya Raman, Los Angeles City Council member for District 4 from 2020 and 2026 mayoral candidate": (
        ("us.alged.person", "70078"),
        ("us.ceda.person", "202000546:202001635"),
        ("us.ceda.person", "202400549:202401593"),
    ),
    "Pete Buttigieg, Mayor of South Bend 2012-2020 and Secretary of Transportation 2021-2025": (
        ("wikidata", "Q7173106"),
        ("us.alged.person", "13139"),
    ),
    "Adrián García, Houston City Council candidate": (
        ("us.alged.person", "50587"),
        ("us.alged.person", "50586"),
    ),
    "F. Michael Kubosh, Houston City Council candidate": (
        ("us.alged.person", "50675"),
        ("us.houston_citysec.person", "michael:kubosh"),
    ),
    "Ana Cubas, Los Angeles City Council candidate": (
        ("us.ceda.person", "201300082:201300330"),
        ("us.alged.person", "69905"),
    ),
    "Augusto Bisani, Los Angeles City Council candidate": (
        ("us.alged.person", "69902"),
        ("us.ceda.person", "200900143:200900522"),
    ),
    "Bob Blumenfield, Los Angeles City Council candidate": (
        ("us.alged.person", "69918"),
        ("us.ceda.person", "202200883:202202056"),
    ),
    "Carolyn Ramsay, Los Angeles City Council candidate": (
        ("us.alged.person", "69944"),
        ("us.ceda.person", "201500058:201500229"),
    ),
    "Christine Essel, Los Angeles City Council candidate": (
        ("us.ceda.person", "200900143:200900524"),
        ("us.alged.person", "69935"),
    ),
    "Cindy Montanez, Los Angeles City Council candidate": (
        ("us.alged.person", "69941"),
        ("us.ceda.person", "201300139:201300516"),
    ),
    "Curren D. Price, Jr., Los Angeles City Council candidate": (
        ("us.ceda.person", "202200886:202202064"),
        ("us.ceda.person", "201300082:201300329"),
        ("us.alged.person", "69943"),
    ),
    "David Ryu, Los Angeles City Council candidate": (
        ("us.ceda.person", "202000546:202001636"),
        ("us.ceda.person", "201500058:201500230"),
        ("us.alged.person", "69959"),
    ),
    "David 'Ty' Vahedi, Los Angeles City Council candidate": (
        ("us.alged.person", "69963"),
        ("us.ceda.person", "200900095:200900399"),
    ),
    "Gilbert 'Gil' Cedillo, Los Angeles City Council candidate": (
        ("us.alged.person", "69980"),
        ("us.ceda.person", "202200879:202202038"),
        ("us.ceda.person", "201300075:201300296"),
        ("us.ceda.person", "201700051:201700196"),
    ),
    "Grace Yoo, Los Angeles City Council candidate": (
        ("us.ceda.person", "202400545:202401574"),
        ("us.ceda.person", "202000542:202001623"),
        ("us.ceda.person", "202400635:202401835"),
        ("us.alged.person", "69988"),
    ),
    "Jay Beeber, Los Angeles City Council candidate": (
        ("us.ceda.person", "201500058:201500237"),
        ("us.ceda.person", "201900034:201900117"),
    ),
    "Joe Bray-Ali, Los Angeles City Council candidate": (
        ("us.ceda.person", "201700051:201700195"),
        ("us.alged.person", "69996"),
    ),
    "John J. Choi, Los Angeles City Council candidate": (
        ("us.ceda.person", "201300077:201300304"),
        ("us.alged.person", "70001"),
    ),
    "John S. Lee, Los Angeles City Council candidate": (
        ("us.ceda.person", "202400546:202401575"),
        ("us.ceda.person", "201900034:201900123"),
        ("us.alged.person", "70019"),
    ),
    "Jose A. Gardea, Los Angeles City Council candidate": (
        ("us.ceda.person", "201300075:201300297"),
        ("us.alged.person", "70009"),
    ),
    "Karo Torossian, Los Angeles City Council candidate": (
        ("us.ceda.person", "201700057:201700233"),
        ("us.alged.person", "70042"),
    ),
    "Kevin De León, Los Angeles City Council candidate": (
        ("us.ceda.person", "202400547:202401582"),
        ("us.ceda.person", "202000544:202001626"),
        ("us.ceda.person", "202400636:202401837"),
        ("us.alged.person", "70040"),
    ),
    "Krystee Clark, Los Angeles City Council candidate": (
        ("us.ceda.person", "201700057:201700219"),
        ("us.alged.person", "70039"),
    ),
    "Loraine Lundquist, Los Angeles City Council candidate": (
        ("us.alged.person", "70047"),
        ("us.ceda.person", "201900034:201900124"),
    ),
    "Mark Ridley-Thomas, Los Angeles City Council candidate": (
        ("us.ceda.person", "202000542:202001620"),
        ("us.alged.person", "70066"),
    ),
    "Marqueece Harris-Dawson, Los Angeles City Council candidate": (
        ("us.alged.person", "70061"),
        ("us.ceda.person", "202400551:202401599"),
    ),
    "Mike Schaefer, Los Angeles City Council candidate": (
        ("us.ceda.person", "201500058:201500240"),
        ("us.ceda.person", "201700057:201700232"),
    ),
    "Mitch O'Farrell, Los Angeles City Council candidate": (
        ("us.ceda.person", "202200980:202202345"),
        ("us.ceda.person", "201300077:201300303"),
        ("us.ceda.person", "202200881:202202048"),
        ("us.alged.person", "70065"),
    ),
    "Monica Rodriguez, Los Angeles City Council candidate": (
        ("us.alged.person", "70067"),
        ("us.ca_la_sov.person", "2026-06-02:CA:0644000:council:7:monica-rodriguez"),
        ("us.ceda.person", "202200885:202202062"),
        ("us.ceda.person", "201700057:201700230"),
    ),
    "Nadine Momoyo Diaz, Los Angeles City Council candidate": (
        ("us.alged.person", "70073"),
        ("us.ceda.person", "202400547:202401578"),
    ),
    "Navraj Singh, Los Angeles City Council candidate": (
        ("us.alged.person", "70079"),
        ("us.ceda.person", "201900034:201900128"),
    ),
    "Nicole Chase, Los Angeles City Council candidate": (
        ("us.alged.person", "70072"),
        ("us.ceda.person", "201700057:201700218"),
    ),
    "Nury Martinez, Los Angeles City Council candidate": (
        ("us.alged.person", "70076"),
        ("us.ceda.person", "201300139:201300517"),
    ),
    "Paul Koretz, Los Angeles City Council candidate": (
        ("us.ceda.person", "200900095:200900396"),
        ("us.alged.person", "70086"),
    ),
    "Paul Krekorian, Los Angeles City Council candidate": (
        ("us.alged.person", "70087"),
        ("us.ceda.person", "200900143:200900526"),
    ),
    "Rudy Melendez, Los Angeles City Council candidate": (
        ("us.ceda.person", "202400548:202401590"),
        ("us.alged.person", "70101"),
    ),
    "Sam Kbushyan, Los Angeles City Council candidate": (
        ("us.ceda.person", "202400548:202401589"),
        ("us.ceda.person", "201300077:201300305"),
    ),
    "Scott Silverstein, Los Angeles City Council candidate": (
        ("us.alged.person", "70120"),
        ("us.ceda.person", "202200883:202202057"),
    ),
    "Tomas O'Grady, Los Angeles City Council candidate": (
        ("us.alged.person", "70126"),
        ("us.ceda.person", "201500058:201500231"),
    ),
    "Tony Cárdenas, Los Angeles City Council candidate": (
        ("us.alged.person", "70122"),
        ("us.alged.person", "70121"),
    ),
    "Chi Ajani Osse, New York City Council candidate": (
        ("us.alged.person", "34826"),
        ("us.nyc_boe.person", "chi-a-osse"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-36:chi-a-osse"),
        ("us.nyc_boe.person", "chi-ajani-osse"),
    ),
    "Danniel S. Maio, New York City Council candidate": (
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-29:danniel-s-maio"),
        ("us.alged.person", "34874"),
    ),
    "Francesca M. Castellanos, New York City Council candidate": (
        ("us.nyc_boe.person", "francesca-m-castellanos"),
        ("us.nyc_boe.person", "francesca-castellanos"),
        ("us.nyc_general.person", "2017-09-12:new-york-city:council-district-10-democratic:francesca-m-castellanos"),
        ("us.alged.person", "34939"),
    ),
    "Jonathan D. Rinaldi, New York City Council candidate": (
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-24:jonathan-d-rinaldi"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-29:jonathan-rinaldi"),
    ),
    "Justin Brannan, New York City Council candidate": (
        ("us.alged.person", "35037"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-47:justin-brannan"),
    ),
    "Justin E. Sanchez, New York City Council candidate": (
        ("us.nyc_boe.person", "justin-e-sanchez"),
        ("us.alged.person", "81057"),
    ),
    "Pamela Hamilton-Johnson, New York City Council candidate": (
        ("us.alged.person", "35327"),
        ("us.alged.person", "35324"),
        ("us.nyc_boe.person", "pamela-a-hamilton-johnson"),
        ("us.nyc_general.person", "2017-09-12:new-york-city:council-district-12-democratic:pamela-a-hamilton-johnson"),
    ),
    "Pierina Ana Sanchez, New York City Council candidate": (
        ("us.nyc_boe.person", "pierina-a-sanchez"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-14:pierina-a-sanchez"),
        ("us.alged.person", "35340"),
        ("us.nyc_boe.person", "pierina-ana-sanchez"),
    ),
    "Shah Shahidul Haque, New York City Council candidate": (
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-25:shah-s-haque"),
        ("us.alged.person", "35443"),
    ),
    "Simcha Felder, New York City Council candidate": (
        ("us.alged.person", "35436"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-44:simcha-felder"),
        ("wikidata", "Q7517469"),
        ("us.klarner.person", "316360"),
        ("us.nyc_recap_wayback.person", "NY:simcha-felder"),
    ),
    "Stylo Sapaskis, New York City Council candidate": (
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-11:stylo-sapaskis"),
        ("us.alged.person", "35470"),
    ),
    "Tanya Carmichael, New York City Council candidate": (
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-16:tanya-carmichael"),
        ("us.alged.person", "35486"),
    ),
    "Yu-Ching James Pai, New York City Council candidate": (
        ("us.alged.person", "35551"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-20:yu-ching-james-pai"),
    ),
    "Pedro Espada Jr., New York State senator": (
        ("us.alged.person", "35319"),
        ("us.klarner.person", "166126"),
        ("wikidata", "Q7159561"),
    ),
    "Pedro G. Espada, New York City Council member": (
        ("us.alged.person", "35319:pedro-g-espada"),
        ("us.klarner.person", "177465"),
    ),
    "Paul Vallone, New York City Council member": (
        ("us.alged.person", "35346:paul-vallone"),
        ("us.nyc_general.person", "2021-11-02:new-york-city:civil-court-district-3-queens:paul-a-vallone"),
    ),
    "Peter F. Vallone Jr., New York City Council member": (
        ("us.alged.person", "35346:peter-f-vallone-jr"),
        ("us.nyc_recap.person", "NY:peter-f-vallone-jr"),
        ("us.nyc_general.person", "2015-11-03:new-york-city:civil-court-district-3-queens:peter-f-vallone-jr"),
    ),
    "Peter F. Vallone, Speaker of the New York City Council": (
        ("us.alged.person", "35346"),
        ("us.algara.person", "NY:peter-f-vallone"),
        ("us.nyc_recap_wayback.person", "NY:peter-f-vallone"),
    ),
    "D. Janele Hyer-Spencer, New York State Assembly member": (
        ("us.klarner.person", "266027"),
        ("us.nyc_recap.person", "NY:d-janele-hyer-spencer"),
    ),
    "Helen Marshall, New York City Council member and Queens Borough President": (
        ("us.alged.person", "35005"),
        ("us.nyc_recap.person", "NY:helen-m-marshall"),
        ("us.nyc_cfb.person", "helen-marshall"),
        ("us.klarner.person", "174270"),
    ),
    "Kevin Brawley, New York City Council and Bronx Borough President candidate": (
        ("us.alged.person", "35146"),
        ("us.nyc_cfb.person", "kevin-brawley"),
    ),
    "Vincent Gentile, New York City Council member": (
        ("us.alged.person", "35508"),
        ("us.elstats_specials.person", "NY:vincent-j-gentile"),
        ("us.alged.person", "31760"),
    ),
    "Robert Jackson, New York City Council member": (
        ("wikidata", "Q16730113"),
        ("us.alged.person", "35382"),
        ("us.nyc_general.person", "2016-09-13:NY:senate:31:dp:robert-jackson"),
    ),
    "Jumaane Williams, New York City Council member": (
        ("us.alged.person", "35139"),
        ("us.nyc_boe.person", "jumaane-d-williams"),
    ),
    "Kalman Yeger, New York City Council member": (
        ("us.alged.person", "35169"),
        ("openstates.person", "ocd-person/ad60765d-3d3c-4523-9c75-0a81af0e85e9"),
    ),
    "Rafael Espinal, New York City Council member": (
        ("us.alged.person", "35368"),
        ("us.klarner.person", "316748"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:rafael-l-espinal-jr"),
        ("us.nyc_recap.person", "NY:rafael-l-espinal-jr"),
    ),
    "Fernando Cabrera, New York City Council member": (
        ("us.alged.person", "34938"),
        ("us.nyc_general.person", "2016-09-13:NY:senate:33:dp:fernando-cabrera"),
        ("us.klarner.person", "330327"),
    ),
    "Steven Matteo, New York City Council member": (
        ("us.alged.person", "35459"),
        ("us.nyc_boe.person", "steven-matteo"),
    ),
    "Jerome X. O'Donovan, New York City Council member": (
        ("us.alged.person", "35104"),
        ("fec.candidate", "H8NY14083"),
    ),
    "John Sabini, New York City Council member": (
        ("us.alged.person", "35120"),
        ("us.nyc_cfb.person", "john-sabini"),
        ("us.klarner.person", "164623"),
    ),
    "Letitia James, New York City Council member": (
        ("wikidata", "Q6533414"),
        ("us.alged.person", "35183"),
        ("us.nyc_recap.person", "NY:letitia-james"),
    ),
    "José M. Serrano, New York City Council member": (
        ("wikidata", "Q6292921"),
        ("us.alged.person", "35126"),
        ("us.nyc_recap.person", "NY:jose-m-serrano"),
    ),
    "José E. Serrano, U.S. Representative": (
        ("bioguide", "S000248"),
        ("us.klarner.person", "177293:jose-e-serrano"),
    ),
    "Daniel J. O'Donnell, New York State Assembly member": (
        ("us.klarner.person", "176905"),
        ("us.state_primaries.person", "NY:assembly:69:DEM:daniel-j-o-donnell"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:daniel-j-o-donnell"),
    ),
    "Elizabeth Crowley, New York City Council member": (
        ("us.alged.person", "34904"),
        ("us.nyc_boe.person", "elizabeth-s-crowley"),
        ("fec.candidate", "H2NY06124"),
        ("us.state_primaries.person", "NY:senate:59:DEM:elizabeth-s-crowley"),
    ),
    "David Weprin, New York City Council member": (
        ("us.alged.person", "34894"),
        ("us.klarner.person", "302575"),
        ("us.nyc_boe.person", "david-i-weprin"),
        ("us.nyc_recap.person", "NY:david-i-weprin"),
        ("us.wikipedia_house_specials.person", "NY:david-weprin"),
    ),
    "Kenneth K. Fisher, New York City Council member": (
        ("us.alged.person", "35150"),
        ("us.nyc_recap_wayback.person", "NY:kenneth-k-fisher"),
    ),
    "Thomas Ognibene, New York City Council member": (
        ("us.alged.person", "35492"),
        ("fec.candidate", "H6NY09103"),
        ("us.klarner.person", "164656"),
    ),
    "Kathryn Freed, New York City Council member": (
        ("us.alged.person", "35152"),
        ("us.nyc_recap.person", "NY:kathryn-e-freed"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:supreme-court-1-new-york:kathryn-e-freed"),
        ("us.nyc_recap_wayback.person", "NY:kathryn-e-freed"),
    ),
    "Erik Martin Dilan, New York City Council member": (
        ("us.alged.person", "34907"),
        ("us.klarner.person", "330671"),
        ("fec.candidate", "H2NY12148"),
        ("us.nyc_general.person", "2026-06-23:NY:assembly:54:democratic:erik-martin-dilan"),
        ("us.nyc_general.person", "2018-11-06:NY:assembly:54:g:erik-martin-dilan"),
    ),
    "Joann Ariola, New York City Council member": (
        ("wikidata", "Q109373922"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:borough-president-queens:joann-ariola"),
    ),
    "Tracy Boyland, New York City Council member": (
        ("us.alged.person", "35484"),
        ("fec.candidate", "H4NY11104"),
    ),
    "Mark Weprin, New York City Council member": (
        ("us.alged.person", "35291"),
        ("us.klarner.person", "173385"),
    ),
    "Vickie Paladino, New York City Council member": (
        ("wikidata", "Q118525516"),
        ("us.klarner.person", "387001"),
    ),
    "Alicka Ampry-Samuel, New York City Council member": (
        ("us.alged.person", "34679"),
        ("us.nyc_boe.person", "alicka-tani-ampry-samuel"),
    ),
    "David Yassky, New York City Council member": (
        ("us.alged.person", "34897"),
        ("fec.candidate", "H6NY11117"),
        ("us.state_primaries.person", "NY:senate:26:DEM:david-yassky"),
    ),
    "Bill de Blasio, New York City Council member": (
        ("wikidata", "Q4911497"),
        ("fec.candidate", "H2NY10282"),
    ),
    "Victor Robles, New York City Council member": (
        ("us.alged.person", "35514"),
        ("us.klarner.person", "175718"),
    ),
    "James Oddo, New York City Council member": (
        ("us.alged.person", "35103"),
        ("us.nyc_recap.person", "NY:james-s-oddo"),
    ),
    "James Gennaro, New York City Council member": (
        ("us.alged.person", "35063"),
        ("us.klarner.person", "289036"),
    ),
    "Mark Gjonaj, New York City Council member": (
        ("us.alged.person", "35240"),
        ("us.klarner.person", "316827"),
    ),
    "Guillermo Linares, New York City Council member": (
        ("us.alged.person", "34977"),
        ("us.klarner.person", "302770"),
        ("us.nyc_general.person", "2016-09-13:NY:assembly:72:dp:guillermo-linares"),
        ("us.nyc_cfb.person", "guillermo-linares"),
        ("fec.candidate", "H6NY13162"),
    ),
    "Melinda Katz, New York City Council member": (
        ("us.alged.person", "35250"),
        ("fec.candidate", "H8NY09117"),
        ("us.klarner.person", "173745"),
        ("us.nyc_general.person", "2019-11-05:new-york-city:district-attorney-queens:melinda-katz"),
        ("us.nyc_recap.person", "NY:melinda-katz"),
    ),
    "Thomas White Jr., New York City Council member": (
        ("us.alged.person", "35501"),
        ("us.nyc_cfb.person", "thomas-white-jr"),
        ("us.nyc_cfb.person", "jr-thomas-white"),
    ),
    "Anthony Como, New York City Council member": (
        ("us.alged.person", "34693"),
        ("us.klarner.person", "302181"),
    ),
    "Donovan Richards, New York City Council member": (
        ("us.alged.person", "34882"),
        ("us.nyc_boe.person", "donovan-j-richards-jr"),
    ),
    "Inez Barron, New York City Council member": (
        ("us.alged.person", "35016"),
        ("us.klarner.person", "289385"),
    ),
    "Margaret Chin, New York City Council member": (
        ("us.alged.person", "35222"),
        ("us.nyc_cfb.person", "margaret-chin"),
    ),
    "James Sanders Jr., New York City Council member": (
        ("wikidata", "Q6142750"),
        ("us.alged.person", "35123"),
    ),
    "Charles Barron, New York City Council member": (
        ("us.alged.person", "34788"),
        ("fec.candidate", "H6NY00060"),
        ("us.klarner.person", "330693"),
        ("us.cage.person", "NY:charles-barron"),
        ("us.nyc_cfb.person", "charles-barron"),
    ),
    "José Rivera, New York City Council member": (
        ("us.alged.person", "35117"),
        ("us.klarner.person", "177566"),
        ("us.nyc_recap.person", "NY:jose-rivera"),
        ("us.nyc_cfb.person", "jose-rivera"),
    ),
    "Jimmy Van Bramer, New York City Council member": (
        ("us.alged.person", "35036"),
        ("us.nyc_recap_wayback.person", "NY:james-g-van-bramer"),
        ("us.nyc_boe.person", "james-g-van-bramer"),
        ("us.nyc_recap.person", "NY:james-g-van-bramer"),
    ),
    "Annette Robinson, New York City Council member": (
        ("us.alged.person", "34740"),
        ("us.nyc_cfb.person", "annette-robinson"),
        ("us.klarner.person", "175884"),
        ("us.nyc_recap_wayback.person", "NY:annette-m-robinson"),
    ),
    "Hiram Monserrate, New York City Council member": (
        ("us.alged.person", "35007"),
        ("us.nyc_general.person", "2026-06-23:NY:senate:13:democratic:hiram-monserrate"),
        ("us.klarner.person", "289045"),
        ("us.nyc_general.person", "2024-06-25:NY:assembly:35:democratic:hiram-monserrate"),
    ),
    "Robert Cornegy Jr., New York City Council member": (
        ("us.alged.person", "35360"),
        ("us.nyc_boe.person", "robert-e-cornegy-jr"),
    ),
    "Joseph Addabbo Jr., New York City Council member": (
        ("wikidata", "Q6280908"),
        ("us.klarner.person", "289049"),
        ("us.nyc_cfb.person", "jr-joseph-addabbo"),
    ),
    "Costa Constantinides, New York City Council member": (
        ("us.alged.person", "34795"),
        ("us.nyc_general.person", "2020-06-23:new-york-city:borough-president-queens-democratic:costa-constantinides"),
    ),
    "Chaim Deutsch, New York City Council member": (
        ("us.alged.person", "34798"),
        ("fec.candidate", "H0NY09114"),
    ),
    "Una Clarke, New York City Council member": (
        ("us.alged.person", "35502"),
        ("fec.candidate", "H0NY11045"),
        ("us.nyc_cfb.person", "una-clarke"),
    ),
    "James E. Davis, New York City Council member": (
        ("wikidata", "Q139655"),
        ("us.klarner.person", "174868"),
    ),
    "Yvette Clarke, New York City Council member": (
        ("bioguide", "C001067"),
        ("us.alged.person", "35545"),
    ),
    "John Liu, New York City Council member": (
        ("wikidata", "Q6244999"),
        ("us.alged.person", "35085"),
    ),
    "Andrew Cohen, New York City Council member": (
        ("us.alged.person", "34692"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:supreme-court-12-bronx:andrew-j-cohen"),
    ),
    "Adolfo Carrión Jr., New York City Council member": (
        ("us.alged.person", "34688"),
        ("us.nyc_cfb.person", "jr-adolfo-carrion"),
        ("us.nyc_recap_wayback.person", "NY:adolfo-carrion"),
        ("us.nyc_recap.person", "NY:adolfo-carrion-jr"),
    ),
    "Julie Won, New York City Council member": (
        ("wikidata", "Q107598267"),
        ("us.oe_primaries_2026.person", "NY:julie-won"),
    ),
    "Eric Ulrich, New York City Council member": (
        ("us.alged.person", "34933"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:eric-a-ulrich"),
        ("us.klarner.person", "316350"),
    ),
    "Darlene Mealy, New York City Council member": (
        ("us.alged.person", "34875"),
        ("us.state_primaries.person", "NY:assembly:55:DEM:darlene-mealy"),
    ),
    "Michael McMahon, New York City Council member": (
        ("bioguide", "M001174"),
        ("us.alged.person", "35263"),
        ("us.alged.person", "33238"),
        ("us.nyc_recap.person", "NY:michael-e-mcmahon"),
    ),
    "Carlina Rivera, New York City Council member": (
        ("wikidata", "Q47008996"),
        ("fec.candidate", "H2NY10324"),
    ),
    "Ritchie Torres, New York City Council member": (
        ("bioguide", "T000486"),
        ("us.alged.person", "35414"),
    ),
    "Keith Powers, New York City Council member": (
        ("wikidata", "Q48742847"),
        ("us.nyc_boe.person", "keith-powers"),
        ("openstates.person", "ocd-person/c99b7832-4dae-4ad3-b94a-41b50f99fd8f"),
    ),
    "Inez Dickens, New York City Council member": (
        ("us.alged.person", "35017"),
        ("us.klarner.person", "371409"),
    ),
    "Martin Malavé Dilan, New York City Council member": (
        ("us.klarner.person", "164882"),
        ("us.alged.person", "35227"),
        ("us.state_primaries.person", "NY:senate:18:DEM:martin-m-dilan"),
    ),
    "Ydanis Rodriguez, New York City Council member": (
        ("us.alged.person", "35552"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:ydanis-rodriguez"),
        ("fec.candidate", "H0NY15269"),
    ),
    "Andrew Eristoff, New York City Council member": (
        ("us.alged.person", "34698"),
        ("us.klarner.person", "165613"),
    ),
    "Vincent Ignizio, New York City Council member": (
        ("us.alged.person", "35510"),
        ("us.klarner.person", "266038"),
    ),
    "Mathieu Eugene, New York City Council member": (
        ("us.alged.person", "35230"),
        ("us.nyc_boe.person", "mathieu-eugene"),
    ),
    "Antonio Reynoso, New York City Council member": (
        ("us.alged.person", "34738"),
        ("us.nyc_boe.person", "antonio-reynoso"),
        ("us.oe_primaries_2026.person", "NY:antonio-reynoso"),
    ),
    "G. Oliver Koppell, New York City Council member": (
        ("us.alged.person", "34976"),
        ("us.klarner.person", "177849"),
    ),
    "Ben Kallos, New York City Council member": (
        ("us.alged.person", "34775"),
        ("us.nyc_boe.person", "ben-kallos"),
    ),
    "Rubén Díaz Sr., New York City Council member": (
        ("us.alged.person", "35365"),
        ("us.klarner.person", "166131"),
        ("fec.candidate", "H0NY15186"),
    ),
    "Rubén Díaz Jr., Bronx Borough President": (
        ("us.klarner.person", "177391"),
        ("us.nyc_general.person", "2017-11-07:new-york-city:borough-president-bronx:ruben-diaz-jr"),
    ),
    "Tony Avella, New York City Council member": (
        ("us.alged.person", "35483"),
        ("us.klarner.person", "302156"),
        ("us.nyc_cfb.person", "anthony-avella-jr"),
    ),
    "Bill Perkins, New York City Council member": (
        ("wikidata", "Q4910470"),
        ("us.alged.person", "34784"),
    ),
    "Erik Bottcher, New York City Council member": (
        ("wikidata", "Q107565790"),
        ("openstates.person", "ocd-person/d55adf3d-ba23-47c8-a844-ee28227983c0"),
    ),
    "Carmen De La Rosa, New York City Council member": (
        ("us.alged.person", "34832"),
        ("us.nyc_general.person", "2020-11-03:NY:assembly:72:g:carmen-de-la-rosa"),
    ),
    "Mercedes Narcisse, New York City Council member": (
        ("us.alged.person", "35267"),
        ("us.state_primaries.person", "NY:senate:19:DEM:mercedes-narcisse"),
    ),
    "Joe Borelli, New York City Council member": (
        ("wikidata", "Q6281611"),
        ("us.klarner.person", "316770"),
        ("us.nyc_general.person", "2019-11-05:new-york-city:public-advocate:joseph-c-borelli"),
    ),
    "Lawrence Warden, New York City Council member": (
        ("us.alged.person", "35205"),
        ("us.state_primaries.person", "NY:senate:36:DEM:lawrence-d-warden"),
    ),
    "Helen Sears, New York City Council member": (
        ("us.alged.person", "35010"),
        ("us.nyc_cfb.person", "helen-sears"),
        ("us.nyc_recap.person", "NY:helen-sears"),
    ),
    "Leroy Comrie, New York City Council member": (
        ("us.alged.person", "35173"),
        ("us.klarner.person", "330248"),
    ),
    "Noach Dear, New York City Council member": (
        ("wikidata", "Q7045291"),
        ("fec.candidate", "H8NY09109"),
        ("us.klarner.person", "165218"),
        ("us.nyc_general.person", "2015-11-03:new-york-city:supreme-court-2-kings:noach-dear"),
        ("us.nyc_recap.person", "NY:noach-dear"),
    ),
    "Nantasha Williams, New York City Council member": (
        ("us.alged.person", "35305"),
        ("us.state_primaries.person", "NY:assembly:33:DEM:nantasha-williams"),
    ),
    "Howard Lasher, New York City Council member": (
        ("us.alged.person", "35004"),
        ("us.klarner.person", "175108"),
    ),
    "Domenic Recchia, New York City Council member": (
        ("us.alged.person", "34879"),
        ("fec.candidate", "H8NY13069"),
    ),
    "Vanessa Gibson, New York City Council member": (
        ("wikidata", "Q7914648"),
        ("us.nyc_recap.person", "NY:vanessa-l-gibson"),
        ("us.klarner.person", "302794"),
        ("us.nyc_boe.person", "vanessa-l-gibson"),
    ),
    "Albert Vann, New York City Council member": (
        ("us.alged.person", "34756"),
        ("us.klarner.person", "175877"),
    ),
    "Anthony Weiner, New York City Council member": (
        ("bioguide", "W000792"),
        ("us.nyc_recap.person", "NY:anthony-d-weiner"),
        ("us.nyc_boe.person", "anthony-d-weiner"),
        ("us.alged.person", "34759"),
    ),
    "Francisco Moya, New York City Council member": (
        ("us.alged.person", "34951"),
        ("us.klarner.person", "302629"),
    ),
    "Peter Koo, New York City Council member": (
        ("us.alged.person", "35329"),
        ("us.klarner.person", "289054"),
    ),
    "Justin Brannan, New York City Council member": (
        ("wikidata", "Q3811588"),
        ("us.nyc_boe.person", "justin-brannan"),
    ),
    "Melissa Mark-Viverito, New York City Council member": (
        ("wikidata", "Q6812788"),
        ("fec.candidate", "H0NY15244"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:melissa-mark-viverito"),
    ),
    "Thomas K. Duane, New York City Council member": (
        ("us.alged.person", "35488"),
        ("us.klarner.person", "165679"),
        ("fec.candidate", "H4NY08027"),
    ),
    "Diana Ayala, New York City Council member": (
        ("us.alged.person", "34842"),
        ("us.nyc_general.person", "2026-06-23:NY:assembly:68:democratic:diana-i-ayala"),
    ),
    "Larry Seabrook, New York City Council member": (
        ("us.alged.person", "35197"),
        ("fec.candidate", "H4NY17069"),
        ("us.klarner.person", "166198"),
    ),
    "Julia Harrison, New York City Council member": (
        ("us.alged.person", "35070"),
        ("us.nyc_cfb.person", "julia-harrison"),
        ("us.klarner.person", "164581"),
    ),
    "Alan Maisel, New York City Council member": (
        ("us.alged.person", "34720"),
        ("us.klarner.person", "277656"),
    ),
    "Rory Lancman, New York City Council member": (
        ("us.alged.person", "35387"),
        ("fec.candidate", "H2NY09102"),
        ("us.klarner.person", "164489"),
    ),
    "Kendall Stewart, New York City Council member": (
        ("us.alged.person", "35166"),
        ("us.nyc_cfb.person", "kendall-stewart"),
    ),
    "Allan W. Jennings Jr., New York City Council member": (
        ("us.alged.person", "34709"),
        ("us.nyc_cfb.person", "allan-jennings"),
        ("us.nyc_cfb.person", "jr-allan-jennings"),
        ("us.nyc_recap.person", "NY:allan-w-jennings-jr"),
        ("us.nyc_recap.person", "NY:allan-w-jennings"),
        ("fec.candidate", "H2NY05084"),
    ),
    "Andrew Lanza, New York City Council member": (
        ("wikidata", "Q4757702"),
        ("us.klarner.person", "277304"),
    ),
    "Chris Banks, New York City Council member": (
        ("wikidata", "Q128304273"),
        ("us.nyc_recap.person", "NY:christopher-w-banks"),
        ("us.nyc_recap.person", "NY:christopher-banks"),
        ("us.klarner.person", "330692"),
    ),
    "Martin Golden, New York City Council member": (
        ("us.alged.person", "35241"),
        ("us.klarner.person", "165294"),
    ),
    "Dan Halloran, New York City Council member": (
        ("us.alged.person", "34867"),
        ("fec.candidate", "H2NY06157"),
    ),
    "Harvey Epstein, New York City Council member": (
        ("us.nyc_boe.person", "harvey-d-epstein"),
        ("us.klarner.person", "386572"),
    ),
    "Corey Johnson, New York City Council member": (
        ("us.alged.person", "34814:corey-johnson"),
        ("us.nyc_boe.person", "corey-d-johnson"),
    ),
    "Gifford Miller, New York City Council member": (
        ("us.alged.person", "34724"),
        ("us.nyc_recap.person", "NY:gifford-miller"),
    ),
    'James "Jamie" Davis Jr., Tensas Parish police juror, 2023 Louisiana House 21 candidate, and 2026 Senate nominee': (
        ("us.sld_specials.person", "LA:james-jamie-davis-jr"),
        ("fec.candidate", "S6LA00615"),
        ("us.la_local.person", "22107:jamie-lil-stump-davis"),
    ),
    "Adina Sash, 2019 New York City Council District 45 candidate": (
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:adina-sash"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:adina-sash"),
    ),
    "Alice Tam Tien, 2024 New York County Civil Court candidate": (
        ("us.nyc_general.person", "2024-06-25:new-york-city:civil-court-district-2-new-york-democratic:alice-tam-tien"),
        ("us.nyc_general.person", "2024-11-05:new-york-city:civil-court-district-2-new-york:alice-tam-tien"),
    ),
    "Anthony Alexis, 2019 New York City Council District 45 candidate": (
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:anthony-alexis"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:anthony-alexis"),
    ),
    "Anthony Catalano, 2018 Richmond County Surrogate candidate": (
        ("us.nyc_general.person", "2018-09-13:new-york-city:surrogate-richmond-conservative:anthony-catalano"),
        ("us.nyc_general.person", "2018-09-13:new-york-city:surrogate-richmond-democratic:anthony-catalano"),
        ("us.nyc_general.person", "2018-09-13:new-york-city:surrogate-richmond-reform:anthony-catalano"),
    ),
    "Cenceria P. Edwards, Brooklyn Assembly and Kings County Civil Court candidate": (
        ("us.nyc_recap.person", "NY:cenceria-p-edwards"),
        (
            "us.nyc_general.person",
            "2014-09-09:new-york-city:civil-court-district-2-kings-democratic:cenceria-p-edwards",
        ),
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-2-kings:cenceria-p-edwards"),
    ),
    "Dawn Simmons, 2017 Harlem City Council and State Senate special election candidate": (
        ("us.nyc_general.person", "2017-02-14:new-york-city:council-district-9:dawn-simmons"),
        ("us.nyc_general.person", "2017-05-23:NY:senate:30:special:dawn-simmons"),
    ),
    "Eric Schumacher, 2020 New York County Civil Court candidate": (
        (
            "us.nyc_general.person",
            "2020-06-23:new-york-city:civil-court-district-1-new-york-democratic:eric-schumacher",
        ),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-new-york:eric-schumacher"),
    ),
    "Eve Cho Guillergan, 2025 Queens County Civil Court candidate": (
        (
            "us.nyc_general.person",
            "2025-06-24:new-york-city:civil-court-district-2-queens-democratic:eve-cho-guillergan",
        ),
        ("us.nyc_general.person", "2025-11-04:new-york-city:civil-court-district-2-queens:eve-cho-guillergan"),
    ),
    "Gina Levy, 2018 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2018-09-13:new-york-city:civil-court-district-8-kings-democratic:gina-levy"),
        ("us.nyc_general.person", "2018-11-06:new-york-city:civil-court-district-8-kings:gina-levy"),
    ),
    "Harold E. Bahr, 2024 New York County Civil Court candidate": (
        ("us.nyc_general.person", "2024-06-25:new-york-city:civil-court-district-2-new-york-democratic:harold-bahr"),
        ("us.nyc_general.person", "2024-11-05:new-york-city:civil-court-new-york:harold-e-bahr"),
    ),
    "Ingrid Joseph, Kings County Civil Court judge and Supreme Court justice": (
        ("us.nyc_recap.person", "NY:ingrid-joseph"),
        ("us.nyc_general.person", "2018-09-13:new-york-city:civil-court-kings-democratic:ingrid-joseph"),
        ("us.nyc_general.person", "2018-11-06:new-york-city:supreme-court-2-kings:ingrid-joseph"),
    ),
    "Janice Robinson, 2024 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2024-06-25:new-york-city:civil-court-district-6-kings-democratic:janice-robinson"),
        ("us.nyc_general.person", "2024-11-05:new-york-city:civil-court-district-6-kings:janice-robinson"),
    ),
    "John Zhuo Wang, 2020 New York County Civil Court candidate": (
        ("us.nyc_general.person", "2020-06-23:new-york-city:civil-court-district-1-new-york-democratic:john-zhuo-wang"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-district-1-new-york:john-zhuo-wang"),
    ),
    "Jovia A. Radix, 2019 New York City Council District 45 candidate": (
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:jovia-a-radix"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:jovia-a-radix"),
    ),
    "Juliette-Noor Haji, 2025 Queens County Civil Court candidate": (
        (
            "us.nyc_general.person",
            "2025-06-24:new-york-city:civil-court-district-1-queens-democratic:juliette-noor-haji",
        ),
        ("us.nyc_general.person", "2025-11-04:new-york-city:civil-court-district-1-queens:juliette-noor-haji"),
    ),
    "L. Rickie Tulloch, Brooklyn Assembly and City Council candidate": (
        ("us.klarner.person", "330623"),
        ("us.nyc_recap.person", "NY:l-rickie-tulloch"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:l-rickie-tulloch"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:l-rickie-tulloch"),
    ),
    "Leigh K. Cheng, 2020 Queens County Civil Court candidate": (
        ("us.nyc_general.person", "2020-06-23:new-york-city:civil-court-district-6-queens-democratic:leigh-k-cheng"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-district-6-queens:leigh-k-cheng"),
    ),
    "Maria Aragona, 2020 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2020-06-23:new-york-city:civil-court-district-3-kings-democratic:maria-aragona"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-district-3-kings:maria-aragona"),
    ),
    "Michael Gerstein, 2015 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2015-09-10:new-york-city:civil-court-district-6-kings-democratic:michael-gerstein"),
        ("us.nyc_general.person", "2015-11-03:new-york-city:civil-court-district-6-kings:michael-gerstein"),
    ),
    "Monique Allen-Davy, 2022 New York State Assembly candidate": (
        ("us.klarner.person", "415244"),
        ("us.nyc_general.person", "2022-05-24:NY:assembly:58:special:monique-allen-davy"),
        ("us.nyc_general.person", "2022-11-08:NY:assembly:58:g:monique-allen-davy"),
    ),
    "Monique Chandler-Waterman, New York State Assembly member": (
        ("wikidata", "Q114397290"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:monique-chandler-waterman"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:monique-chandler-waterman"),
    ),
    "Morton M. Avigdor, 2016 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2016-09-13:new-york-city:civil-court-district-5-kings-democratic:morton-m-avigdor"),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-district-5-kings:morton-m-avigdor"),
    ),
    "Pamela Stewart-Martinez, Bronx Assembly and State Senate candidate": (
        ("us.klarner.person", "387085"),
        ("us.state_primaries.person", "NY:assembly:87:DEM:pamela-stewart-martinez"),
        ("us.nyc_general.person", "2018-04-24:NY:senate:32:special:pamela-stewart-martinez"),
        ("us.nyc_general.person", "2018-11-06:NY:senate:32:g:pamela-stewart-martinez"),
    ),
    "Rachel E. Freier, 2016 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2016-09-13:new-york-city:civil-court-district-5-kings-democratic:rachel-e-freier"),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-district-5-kings:rachel-e-freier"),
    ),
    "Ronald Castorina Jr., New York State Assembly member and 2018 Richmond County Surrogate candidate": (
        ("us.klarner.person", "371365"),
        ("us.nyc_general.person", "2018-09-13:new-york-city:surrogate-richmond-reform:ronald-castorina-jr"),
        ("us.nyc_general.person", "2018-09-13:new-york-city:surrogate-richmond-conservative:ronald-castorina-jr"),
        ("us.nyc_general.person", "2018-11-06:new-york-city:surrogate-richmond:ronald-castorina-jr"),
    ),
    "Sabrina B. Kraus, New York County Civil Court candidate": (
        ("us.nyc_recap.person", "NY:sabrina-b-kraus"),
        (
            "us.nyc_general.person",
            "2016-09-13:new-york-city:civil-court-district-6-new-york-democratic:sabrina-b-kraus",
        ),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-district-6-new-york:sabrina-b-kraus"),
    ),
    "Sharon Clarke, 2014 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2014-09-09:new-york-city:civil-court-district-6-kings-democratic:sharon-clarke"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-6-kings:sharon-clarke"),
    ),
    "Susan Quirk, 2016 Kings County Civil Court candidate": (
        ("us.nyc_general.person", "2016-09-13:new-york-city:civil-court-district-3-kings-democratic:susan-quirk"),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-district-3-kings:susan-quirk"),
    ),
    "Thomas G. Wright-Fernandez, 2025 Queens County Civil Court candidate": (
        (
            "us.nyc_general.person",
            "2025-06-24:new-york-city:civil-court-district-1-queens-democratic:thomas-g-wright-fernandez",
        ),
        ("us.nyc_general.person", "2025-11-04:new-york-city:civil-court-district-2-queens:thomas-g-wright-fernandez"),
    ),
    "Victor A. Jordan, Brooklyn Assembly and City Council candidate": (
        ("us.klarner.person", "330622"),
        ("us.nyc_boe.person", "victor-jordan"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:victor-jordan"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:victor-jordan"),
        ("us.nyc_general.person", "2016-09-13:NY:assembly:42:dp:victor-a-jordan"),
    ),
    "Wanda Y. Negron, 2020 Bronx County Civil Court candidate": (
        ("us.nyc_general.person", "2020-06-23:new-york-city:civil-court-district-2-bronx-democratic:wanda-y-negron"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-district-2-bronx:wanda-y-negron"),
    ),
    "Wendy C. Li, 2018 New York County Civil Court candidate": (
        ("us.nyc_general.person", "2018-09-13:new-york-city:civil-court-district-2-new-york-democratic:wendy-c-li"),
        ("us.nyc_general.person", "2018-11-06:new-york-city:civil-court-district-2-new-york:wendy-c-li"),
    ),
    "Wyatt N. Gibbons, Queens County Civil Court judge and Supreme Court justice": (
        ("us.nyc_general.person", "2019-06-25:new-york-city:civil-court-queens-democratic:wyatt-n-gibbons"),
        ("us.nyc_general.person", "2019-11-05:new-york-city:supreme-court-11-queens:wyatt-n-gibbons"),
    ),
    "Xamayla Rose, 2019 New York City Council District 45 candidate": (
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45:xamayla-rose"),
        ("us.nyc_general.person", "2019-05-14:new-york-city:council-district-45-democratic:xamayla-rose"),
    ),
    "Yuh-Line Niou, New York State Assembly member": (
        ("fec.candidate", "H2NY10241"),
        ("us.klarner.person", "371388"),
        ("us.nyc_general.person", "2016-04-19:NY:assembly:65:special:yuh-line-niou"),
        ("us.nyc_general.person", "2016-09-13:NY:assembly:65:dp:yuh-line-niou"),
        ("us.nyc_general.person", "2016-11-08:NY:assembly:65:g:yuh-line-niou"),
        ("us.state_primaries.person", "NY:assembly:65:DEM:yuh-line-niou"),
        ("us.nyc_general.person", "2020-11-03:NY:assembly:65:g:yuh-line-niou"),
    ),
    "Heshy Tischler, Brooklyn City Council candidate": (
        ("us.alged.person", "35013"),
        ("us.nyc_boe.person", "heshy-tischler"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-44:heshy-tischler"),
    ),
    "Clifford A. Hagen, 2025 New York City Council District 51 candidate": (
        ("us.nyc_boe.person", "clifford-a-hagen"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:council-district-51:clifford-a-hagen"),
    ),
    "Scott M. Stringer, Assembly member, Manhattan Borough President, and New York City Comptroller": (
        ("us.klarner.person", "176753"),
        ("us.nyc_recap.person", "NY:scott-m-stringer"),
        ("us.nyc_recap_wayback.person", "NY:scott-m-stringer"),
        ("us.nyc_cfb.person", "scott-m-stringer"),
    ),
    "Curtis Sliwa, 2021 and 2025 Republican nominee for mayor of New York City": (
        ("us.alged.person", "35566"),
        ("us.nyc_boe.person", "curtis-a-sliwa"),
    ),
    "Michael Blake, Bronx Assembly member and 2019 Public Advocate and 2025 mayoral candidate": (
        ("fec.candidate", "H0NY15194"),
        ("us.klarner.person", "330764"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:michael-a-blake"),
        ("us.nyc_boe.person", "michael-blake"),
    ),
    "Anthony L. Herbert, Brooklyn City Council, Assembly, State Senate, and Public Advocate candidate": (
        ("us.klarner.person", "265644"),
        ("us.alged.person", "34707"),
        ("us.nyc_recap.person", "NY:anthony-l-herbert"),
        ("us.nyc_boe.person", "anthony-l-herbert"),
        ("us.nyc_general.person", "2019-02-26:new-york-city:public-advocate:anthony-tony-herbert"),
    ),
    "Jose A. Padilla Jr., Bronx City Council District 15 candidate": (
        ("us.nyc_boe.person", "jose-a-padilla-jr"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:council-district-15:jose-a-padilla-jr"),
    ),
    "Cordell Cleare, New York State Senate member": (
        ("wikidata", "Q28536831"),
        ("us.nyc_boe.person", "cordell-cleare"),
    ),
    "Yudelka Tapia, New York State Assembly member": (
        ("wikidata", "Q109920524"),
        ("us.nyc_boe.person", "yudelka-tapia"),
    ),
    "Soma S. Syed, Queens Civil Court judge and Supreme Court justice": (
        ("us.nyc_general.person", "2021-11-02:new-york-city:civil-court-queens:soma-s-syed"),
        ("us.nyc_boe.person", "soma-s-syed"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:supreme-court-11-queens:soma-s-syed"),
    ),
    "Robert D. Siano, Bronx lawyer and New York City Board of Elections commissioner": (
        ("us.alged.person", "30591:robert-siano"),
        ("us.nyc_recap.person", "NY:robert-d-siano"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-2-bronx:robert-siano"),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-bronx:robert-d-siano"),
        ("us.fec.person", "NY:robert-siano"),
        ("us.state_primaries.person", "NY:senate:12:NY:Reform:robert-siano"),
    ),
    "Andrew M. Cuomo, Governor of New York": (
        ("wikidata", "Q11673"),
        ("us.nyc_general.person", "2018-11-06:NY:governor:andrew-m-cuomo-kathy-c-hochul"),
    ),
    "Kathy Hochul, Governor of New York": (
        ("wikidata", "Q45956"),
        ("us.nyc_general.person", "2022-11-08:NY:governor:kathy-c-hochul-antonio-delgado"),
    ),
    "Kenneth Schaeffer, 2002 and 2014 Kings County Supreme Court candidate": (
        ("us.nyc_recap_wayback.person", "NY:kenneth-schaeffer"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:supreme-court-2-kings:kenneth-schaeffer"),
    ),
    "Carolyn E. Wade, Kings County Civil Court judge": (
        ("us.nyc_recap.person", "NY:carolyn-e-wade"),
        ("us.nyc_general.person", "2017-11-07:new-york-city:civil-court-kings:carolyn-e-wade"),
    ),
    "Jacqueline D. Williams, Kings County Civil Court judge": (
        ("us.nyc_recap.person", "NY:jacqueline-d-williams"),
        ("us.nyc_general.person", "2016-11-08:new-york-city:civil-court-kings:jacqueline-d-williams"),
    ),
    "John D'Emic, 2000 and 2002 Kings County Civil Court candidate": (
        ("us.nyc_recap_wayback.person", "NY:john-d-emic"),
        ("us.nyc_recap_wayback.person", "NY:john-demic"),
    ),
    "Robin K. Sheares, Kings County Civil Court judge": (
        ("us.nyc_recap.person", "NY:robin-k-sheares"),
        ("us.nyc_general.person", "2017-11-07:new-york-city:civil-court-kings:robin-k-sheares"),
    ),
    "Sharen D. Hudson, Kings County Civil Court judge": (
        ("us.nyc_recap.person", "NY:sharen-d-hudson"),
        ("us.nyc_general.person", "2021-11-02:new-york-city:civil-court-kings:sharen-d-hudson"),
    ),
    "David Rosado, Bronx Assembly member and 1993 City Council District 17 candidate": (
        ("us.klarner.person", "166123"),
        ("us.nyc_cfb.person", "david-rosado"),
    ),
    "Jon Del Giorno, 1991 New York City Council District 50 candidate": (
        ("us.alged.person", "35064"),
        ("us.nyc_cfb.person", "jon-del-giorno"),
    ),
    "Mujib U. Rahman, Queens City Council District 24 candidate": (
        ("us.alged.person", "35277:mujib-rahman"),
        ("us.nyc_boe.person", "mujib-u-rahman"),
    ),
    "Richard Soto, 1997 New York City Council District 14 candidate": (
        ("us.alged.person", "35409"),
        ("us.nyc_cfb.person", "richard-soto"),
    ),
    "Robert Miller, Brooklyn City Council District 44 candidate": (
        ("us.alged.person", "35396"),
        ("us.nyc_cfb.person", "robert-miller"),
    ),
    "Sergio Villaverde, Bronx City Council District 14 candidate": (
        ("us.alged.person", "35477"),
        ("us.nyc_cfb.person", "sergio-villaverde"),
    ),
    "Ann E. O'Shea, New York County Civil Court judge": (
        ("us.nyc_recap.person", "NY:ann-e-o-shea"),
        ("us.nyc_recap_wayback.person", "NY:ann-e-oshea"),
    ),
    "Geoffrey A. Davis, Brooklyn Assembly District 43 candidate": (
        ("us.alged.person", "34970"),
        ("us.nyc_general.person", "2015-05-05:NY:assembly:43:special:geoffrey-a-davis"),
    ),
    "Hector R. Ramirez, Queens Assembly District 86 candidate": (
        ("us.klarner.person", "177245"),
        ("us.nyc_general.person", "2016-09-13:NY:assembly:86:dp:hector-r-ramirez"),
    ),
    "Illapa Sairitupac, Manhattan Assembly District 65 candidate": (
        ("wikidata", "Q140365972"),
        ("us.nyc_general.person", "2022-06-28:NY:assembly:65:dp:illapa-sairitupac"),
    ),
    "Jessica González-Rojas, New York State Assembly member": (
        ("openstates.person", "ocd-person/5a115673-aa3c-4518-94bc-b2a5dadeb8af"),
        ("us.nyc_general.person", "2022-11-08:NY:assembly:34:g:jessica-gonzalez-rojas"),
    ),
    "Lucretia Regina-Potter, Brooklyn Assembly District 46 and City Council District 43 candidate": (
        ("us.nyc_general.person", "2014-09-09:NY:assembly:46:rp:lucretia-regina-potter"),
        ("us.nyc_general.person", "2015-11-03:NY:assembly:46:lucretia-regina-potter"),
        ("us.nyc_general.person", "2016-11-08:NY:assembly:46:g:lucretia-regina-potter"),
        ("us.nyc_general.person", "2017-09-12:new-york-city:council-district-43-republican:lucretia-regina-potter"),
    ),
    "Maritza Davila, New York State Assembly member": (
        ("openstates.person", "ocd-person/6dfd759c-edcb-45d9-ac9a-9064a69d5f4a"),
        ("us.alged.person", "35225"),
    ),
    "Mathylde Frontus, New York State Assembly member": (
        ("us.klarner.person", "386488"),
        ("us.nyc_general.person", "2018-09-13:NY:assembly:46:dp:mathylde-frontus"),
    ),
    "Michael G. Miller, New York State Assembly member": (
        ("us.klarner.person", "302625"),
        ("us.nyc_general.person", "2020-06-23:NY:assembly:38:dp:michael-g-miller"),
    ),
    "Michele N. Adolphe, Brooklyn Assembly District 42 candidate": (
        ("us.klarner.person", "330620"),
        ("us.nyc_recap.person", "NY:michele-n-adolphe"),
    ),
    "Richard Taylor, Brooklyn Assembly District 56 candidate": (
        ("us.klarner.person", "175876"),
        ("us.alged.person", "35413"),
    ),
    "J. Machelle Sweeting, New York County Civil Court judge": (
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-10-new-york:j-machelle-sweeting"),
        ("us.nyc_general.person", "2024-11-05:new-york-city:civil-court-district-10-new-york:j-machelle-sweeting"),
    ),
    "Joseph Esposito, Queens County Civil Court judge": (
        ("us.nyc_recap_wayback.person", "NY:joseph-esposito"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-1-queens:joseph-esposito"),
    ),
    "Lizbeth Gonzalez, Bronx County Civil Court judge": (
        ("us.nyc_recap_wayback.person", "NY:lizbeth-gonzalez"),
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-2-bronx:lizbeth-gonzalez"),
    ),
    "Lola Waterman, Kings County Civil Court judge": (
        ("us.nyc_general.person", "2021-06-22:new-york-city:civil-court-district-2-kings-democratic:lola-waterman"),
        ("us.nyc_general.person", "2023-11-07:new-york-city:civil-court-district-2-kings:lola-waterman"),
    ),
    "Rachel Amy Adams, Kings County Civil Court judge": (
        ("us.nyc_recap_wayback.person", "NY:rachel-amy-adams"),
        ("us.nyc_recap.person", "NY:rachel-amy-adams"),
    ),
    "Isiris Isela Isaac, Kings County Civil Court judge": (
        (
            "us.nyc_general.person",
            "2014-09-09:new-york-city:civil-court-district-6-kings-democratic:isiris-isela-isaac",
        ),
        (
            "us.nyc_general.person",
            "2015-09-10:new-york-city:civil-court-district-6-kings-democratic:isiris-isela-isaac",
        ),
    ),
    "Betty Williams, Kings County Civil Court judge": (
        ("us.nyc_recap_wayback.person", "NY:betty-williams"),
        ("us.nyc_recap.person", "NY:betty-williams"),
    ),
    "Jose A. Padilla Jr., New York County Civil Court judge": (
        ("us.nyc_general.person", "2014-11-04:new-york-city:civil-court-district-8-new-york:jose-a-padilla-jr"),
        ("us.nyc_general.person", "2024-11-05:new-york-city:civil-court-district-8-new-york:jose-a-padilla-jr"),
    ),
    "Lisa S. Headley, New York County Civil Court judge": (
        ("us.nyc_general.person", "2015-11-03:new-york-city:civil-court-district-8-new-york:lisa-s-headley"),
        ("us.nyc_general.person", "2025-11-04:new-york-city:civil-court-district-8-new-york:lisa-s-headley"),
    ),
    "Gerald Lebovits, New York County Civil Court judge": (
        ("us.nyc_recap.person", "NY:gerald-lebovits"),
        ("us.nyc_general.person", "2020-11-03:new-york-city:civil-court-district-9-new-york:gerald-lebovits"),
    ),
}
HONORIFICS = re.compile(
    r"^(?:(?:the\s+)?(?:rt\.?\s+hon\.?|right\s+honou?rable|honou?rable|very\s+rev(?:erend|d)?\.?|rev(?:erend|d)?\.?)\s+"
    r"|(?:mr|mrs|ms|miss|mx|dr|sir|dame|prof(?:essor)?)\.?\s+)+",
    re.IGNORECASE,
)
PLACEHOLDERS = re.compile(
    r"\b(unknown|scatter\w*|write[- ]?ins?|all other|others?|blank|void|none of|uncommitted|vacan\w*|no candidate)\b"
)


def words(text: str) -> tuple[str, frozenset[str]] | None:
    folded = "".join(
        c for c in unicodedata.normalize("NFKD", text.lower().replace("ı", "i")) if not unicodedata.combining(c)
    )
    folded = re.sub(r"\([^)]*\)|\"[^\"]*\"|“[^”]*”", " ", folded)
    folded = re.sub(r"(?<=[a-z])-(?=[a-z])", "", folded)
    if PLACEHOLDERS.search(folded):
        return None
    parts = [part for part in re.split(r"[^a-z]+", folded) if part]
    if not parts:
        return None
    kept = [parts[0], *(part for part in parts[1:] if len(part) > 1 or part in SUFFIXES)]
    if len(kept) < 2:
        return None
    return " ".join(kept), frozenset(part for part in parts[1:] if len(part) == 1)


def emit() -> Path:
    with connect() as conn:
        conn.execute("set statement_timeout = 0")
        busy: set[str] = {
            pipeline
            for (pipeline,) in conn.execute(
                "select distinct pipeline from changeset where status in ('draft', 'pending_review')"
            ).fetchall()
        }
        created: dict[UUID, datetime] = dict(
            conn.execute("select id, created_at from entity where type = 'person'").fetchall()
        )
        born: dict[UUID, date] = dict(
            conn.execute("select id, birth_date from person where birth_date is not null").fetchall()
        )
        died: dict[UUID, date] = dict(
            conn.execute("select id, death_date from person where death_date is not null").fetchall()
        )
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                "Members of the House of Commons joined across seats and by-elections, people and party labels of one "
                "state or country that sources spelled apart joined by hand, and preferred names tidied"
            ),
            polity=None,
            kind="match",
        )

        if not {"gb.byelections", "gb.umit"} <= busy:
            lineage: dict[UUID, UUID] = {}

            def party_root(node: UUID) -> UUID:
                lineage.setdefault(node, node)
                while lineage[node] != node:
                    lineage[node] = lineage[lineage[node]]
                    node = lineage[node]
                return node

            def fold(text: str) -> str:
                return " ".join(re.findall(r"[a-z]+", re.sub(r"\([^)]*\)", " ", text.lower()).replace("&", "and")))

            for left, right in conn.execute(
                """select coalesce(a.into_id, r.from_party_id), coalesce(b.into_id, r.to_party_id) from party_relation r
                   left join entity_merge a on a.entity_id = r.from_party_id
                   left join entity_merge b on b.entity_id = r.to_party_id
                   where r.kind in ('merged_into', 'successor_of', 'refounded_as', 'absorbed_by')"""
            ).fetchall():
                lineage[party_root(left)] = party_root(right)
            linked: dict[UUID, set[UUID]] = defaultdict(set)
            for left, right in conn.execute(
                """select a.id, b.id from crosswalk c join boundary_set s on s.id = c.to_boundary_set_id
                   join crosswalk_weight w on w.crosswalk_id = c.id
                   join area a on a.k = w.from_k join area b on b.k = w.to_k
                   where s.scheme_code = 'gb.pcon' and w.weight > 0"""
            ).fetchall():
                linked[left].add(right)
                linked[right].add(left)
            seated: dict[UUID, str] = {
                area: fold(text)
                for area, text in conn.execute(
                    """select n.entity_id, n.text from name n join area a on a.id = n.entity_id
                       where a.scheme_code = 'gb.pcon' and n.is_preferred"""
                ).fetchall()
            }
            races: dict[UUID, set[tuple[UUID, date]]] = defaultdict(set)
            seats: dict[UUID, list[tuple[date, UUID | None, UUID | None]]] = defaultdict(list)
            wins: dict[UUID, set[tuple[date, str]]] = defaultdict(set)
            for person, polity, day, area, party, won in conn.execute(
                """select coalesce(m.into_id, cy.person_id), coalesce(u.polity_id, e.polity_id), e.date_from,
                          k.district_area_id, coalesce(p.into_id, o.party_id),
                          exists (select from outcome t where t.option_id = o.id and t.kind in ('won', 'elected')
                                  and (t.candidacy_id is null or t.candidacy_id = cy.id))
                   from candidacy cy
                   left join entity_merge m on m.entity_id = cy.person_id
                   join contest_option o on o.id = cy.option_id join contest k on k.id = o.contest_id
                   join election e on e.id = k.election_id left join election u on u.id = e.parent_id
                   left join entity_merge p on p.entity_id = o.party_id
                   where e.date_from is not null and e.polity_id in (
                     select distinct e.polity_id from election e join changeset c on c.id = e.changeset_id
                     where c.pipeline = 'gb.byelections')"""
            ).fetchall():
                races[person].add((polity, day))
                seats[person].append((day, area, None if party is None else party_root(party)))
                if won and area in seated:
                    wins[person].add((day, seated[area]))
            titles = re.compile(r"^((sir|dr|rev|hon|lord|lady|dame|col|capt|maj|gen|mr|mrs|miss)\.? )+", re.IGNORECASE)
            known: dict[tuple[str, frozenset[str]], set[UUID]] = defaultdict(set)
            for person, text in conn.execute(
                """with holder as (
                     select distinct coalesce(m.into_id, x.entity_id) as person from external_id x
                     left join entity_merge m on m.entity_id = x.entity_id
                     where x.scheme in ('gb.umit.person', 'mnis', 'wikidata'))
                   select h.person, n.text from holder h join name n on n.entity_id = h.person
                   union all
                   select h.person, n.text from holder h join entity_merge m on m.into_id = h.person
                   join name n on n.entity_id = m.entity_id"""
            ).fetchall():
                if person in races and (named := words(titles.sub("", text))) is not None:
                    known[named].add(person)

            def apart(person: UUID, other: UUID) -> bool:
                return (
                    bool(races[person] & races[other])
                    or not any(
                        polity == theirs and abs((day - when).days) <= NEAR
                        for polity, day in races[person]
                        for theirs, when in races[other]
                    )
                    or (person in born and other in born and born[person] != born[other])
                    or any(
                        one in died and min(day for _, day in races[two]) > died[one] + timedelta(days=365)
                        for one, two in ((person, other), (other, person))
                    )
                )

            def nearest_party(person: UUID, other: UUID) -> bool:
                pair = min(
                    ((mine, theirs) for mine in seats[person] for theirs in seats[other]),
                    key=lambda pair: abs((pair[0][0] - pair[1][0]).days),
                )
                return pair[0][2] is not None and pair[0][2] == pair[1][2]

            if "gb.umit" not in busy:
                held_ids: dict[UUID, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
                for person, scheme, value in conn.execute(
                    """select coalesce(m.into_id, x.entity_id), x.scheme, x.value from external_id x
                       left join entity_merge m on m.entity_id = x.entity_id
                       where x.scheme in ('gb.umit.person', 'mnis', 'wikidata')"""
                ).fetchall():
                    held_ids[person][scheme].add(value.strip('"'))
                terms: dict[str, set[tuple[date, str]]] = defaultdict(set)
                for row in json.loads(raw.cached(commons.SOURCE, commons.SERVICE).path.read_text(encoding="utf-8"))[
                    "results"
                ]["bindings"]:
                    if "start" in row and "districtLabel" in row:
                        terms[row["item"]["value"].rsplit("/", 1)[1]].add(
                            (date.fromisoformat(row["start"]["value"][:10]), fold(row["districtLabel"]["value"]))
                        )
                stood: dict[str, set[tuple[date, str | None]]] = defaultdict(set)
                for row in json.loads(
                    raw.cached(wikidata_links.SOURCE, wikidata_links.CANDIDACIES).path.read_text(encoding="utf-8")
                )["results"]["bindings"]:
                    stood[row["item"]["value"].rsplit("/", 1)[1]].add(
                        (
                            date.fromisoformat(row["day"]["value"][:10]),
                            fold(row["districtLabel"]["value"]) if "districtLabel" in row else None,
                        )
                    )
                contested: dict[UUID, set[tuple[date, str]]] = defaultdict(set)
                for person, schemes in held_ids.items():
                    for number in schemes.get("mnis", ()):
                        try:
                            artifact = raw.cached(mnis.SOURCE, mnis.BIOGRAPHY.format(number))
                        except LookupError:
                            continue
                        biography = json.loads(artifact.path.read_text(encoding="utf-8")).get("value", {})
                        contested[person].update(
                            (date.fromisoformat(entry["startDate"][:10]), fold(entry["name"]))
                            for entry in [
                                *(biography.get("electionsContested") or []),
                                *(biography.get("representations") or []),
                            ]
                            if entry.get("startDate") and entry.get("house") == 1
                        )
                sittings: dict[UUID, list[tuple[date, date | None]]] = defaultdict(list)
                for person, start, end in conn.execute(
                    """select coalesce(m.into_id, t.person_id), t.from_date, t.to_date from tenure t
                       join changeset c on c.id = t.changeset_id left join entity_merge m on m.entity_id = t.person_id
                       where c.pipeline in ('gb.tenures', 'gb.members') and t.from_date is not null"""
                ).fetchall():
                    sittings[person].append((start, end))

                def ran(person: UUID) -> set[tuple[date, str]]:
                    return {
                        (day, seated[area]) for day, area, _ in seats[person] if area is not None and area in seated
                    }

                def signals(person: UUID, other: UUID) -> set[str]:
                    found: set[str] = set()
                    for one, two in ((person, other), (other, person)):
                        items = held_ids[one].get("wikidata", set())
                        if any(
                            abs((day - start).days) <= 60 and seat == district
                            for item in items
                            for start, district in terms.get(item, ())
                            for day, seat in wins[two]
                        ):
                            found.add("wikidata term")
                        if any(
                            abs((day - when).days) <= 45 and district in (None, seat)
                            for item in items
                            for when, district in stood.get(item, ())
                            for day, seat in ran(two)
                        ):
                            found.add("wikidata candidacy")
                        if any(
                            abs((day - when).days) <= 3 and seat == place
                            for when, place in contested.get(one, ())
                            for day, seat in ran(two)
                        ):
                            found.add("mnis")
                        if any(
                            end is not None and 0 <= (start - end).days <= 60
                            for _, end in sittings[one]
                            for start, _ in sittings[two]
                        ):
                            found.add("tenure")
                    return found

                umit_root: dict[UUID, UUID] = {}

                def umit_find(node: UUID) -> UUID:
                    umit_root.setdefault(node, node)
                    while umit_root[node] != node:
                        umit_root[node] = umit_root[umit_root[node]]
                        node = umit_root[node]
                    return node

                edges: Counter[str] = Counter()
                hard: set[UUID] = set()
                soft: list[tuple[UUID, UUID]] = []
                for key, everyone in known.items():
                    people = sorted(person for person in everyone if held_ids[person].get("gb.umit.person"))
                    for index, person in enumerate(people):
                        for other in people[index + 1 :]:
                            if apart(person, other) or any(
                                held_ids[person].get(scheme)
                                and held_ids[other].get(scheme)
                                and held_ids[person][scheme] != held_ids[other][scheme]
                                for scheme in ("mnis", "wikidata")
                            ):
                                continue
                            if found := signals(person, other):
                                edges.update(found)
                                hard.update((person, other))
                                umit_root[umit_find(person)] = umit_find(other)
                            elif (
                                len(key[0].split()) >= 3
                                and any(
                                    area is not None and (area == seat or seat in linked[area])
                                    for _, area, _ in seats[person]
                                    for _, seat, _ in seats[other]
                                )
                                and nearest_party(person, other)
                            ):
                                soft.append((person, other))
                ends = Counter(person for pair in soft for person in pair)
                for person, other in soft:
                    if person not in hard and other not in hard and ends[person] == ends[other] == 1:
                        edges["soft"] += 1
                        umit_root[umit_find(person)] = umit_find(other)
                clusters: dict[UUID, set[UUID]] = defaultdict(set)
                for person in list(umit_root):
                    clusters[umit_find(person)].add(cs.survivors.get(person, person))
                umit_joined = umit_refused = 0
                for group in clusters.values():
                    if len(group) < 2:
                        continue
                    if any(
                        len({value for person in group for value in held_ids[person].get(scheme, ())}) > 1
                        for scheme in ("mnis", "wikidata")
                    ) or any(races[one] & races[two] for one in group for two in group if one != two):
                        umit_refused += 1
                        continue
                    survivor = max(
                        group,
                        key=lambda person: (
                            any(scheme in held_ids[person] for scheme in ("mnis", "wikidata")),
                            len(races[person]),
                            -created[person].timestamp(),
                            -person.int,
                        ),
                    )
                    for person in group:
                        if person != survivor:
                            for row in cs.rows.get("entity_merge", []):
                                if row["into_id"] == person and isinstance(row["entity_id"], UUID):
                                    row["into_id"] = survivor
                                    cs.survivors[row["entity_id"]] = survivor
                                    cs.merged.setdefault(str(survivor), []).append(str(row["entity_id"]))
                            cs.merged.pop(str(person), None)
                            cs.merge(person, survivor)
                            races[survivor] |= races[person]
                            seats[survivor] += seats[person]
                            umit_joined += 1
                print(
                    f"{umit_joined} Umit records joined across seats ({dict(edges)}), "
                    f"{umit_refused} groups refused for conflicting ids or races"
                )

            if "gb.byelections" not in busy:
                alone: dict[UUID, set[tuple[str, frozenset[str]]]] = defaultdict(set)
                for person, text in conn.execute(
                    """select x.entity_id, n.text from external_id x join name n on n.entity_id = x.entity_id
                       where x.scheme = 'gb.byelections.person'
                         and not exists (select from entity_merge m where m.entity_id = x.entity_id)
                         and not exists (select from external_id y where y.entity_id = x.entity_id and y.scheme <> x.scheme)"""
                ).fetchall():
                    if (named := words(titles.sub("", text))) is not None:
                        alone[person].add(named)
                joined = doubtful = weak = 0
                for person, keys in alone.items():
                    if person in cs.survivors:
                        continue
                    found = {
                        cs.survivors.get(other, other)
                        for key in keys
                        for other in known.get(key, ())
                        if other != person and not apart(person, other)
                    }
                    if len(found) > 1:
                        doubtful += 1
                        continue
                    if not found:
                        continue
                    other = found.pop()
                    if (
                        any(
                            len(key[0].split()) >= 3
                            for key in keys
                            if other in {cs.survivors.get(one, one) for one in known.get(key, ())}
                        )
                        or any(
                            area is not None and (area == seat or seat in linked[area])
                            for _, area, _ in seats[person]
                            for _, seat, _ in seats[other]
                        )
                        or nearest_party(person, other)
                    ):
                        cs.merge(person, other)
                        joined += 1
                    else:
                        weak += 1
                print(
                    f"{joined} by-election people joined to their other races, {weak} with too little evidence, "
                    f"{doubtful} with more than one match"
                )

        parties: dict[UUID, tuple[str, int, bool, set[str]]] = {
            party: (polity, options, linked, set(writers))
            for party, polity, options, linked, writers in conn.execute(
                """select p.id, p.polity_id::text, (select count(*) from contest_option o where o.party_id = p.id),
                          exists (select from external_id x where x.entity_id = p.id and x.scheme = 'wikidata'),
                          array_remove(array[c.pipeline] || array(select distinct w.pipeline from contest_option o
                                       join changeset w on w.id = o.changeset_id where o.party_id = p.id), null)
                   from party p join changeset c on c.id = p.changeset_id
                   where p.id = any(%s) and not exists (select from entity_merge m where m.entity_id = p.id)""",
                [[UUID(party) for group in PARTIES.values() for party in group]],
            ).fetchall()
        }
        for label, group in PARTIES.items():
            members = [UUID(party) for party in group]
            if not all(party in parties for party in members):
                print(f"{label}: already merged or missing")
                continue
            if len({parties[party][0] for party in members}) > 1:
                raise ValueError(f"{label}: parties of different polities")
            if any(parties[party][3] & busy for party in members):
                print(f"{label}: deferred")
                continue
            survivor = max(members, key=lambda party: (parties[party][2], parties[party][1]))
            for party in members:
                if party != survivor:
                    cs.merge(party, survivor)
        nuances: dict[str, list[tuple[UUID, str | None, int]]] = defaultdict(list)
        for party, text, item, options in conn.execute(
            """select p.id, n.text,
                      (select x.value from external_id x where x.entity_id = p.id and x.scheme = 'wikidata' limit 1),
                      (select count(*) from contest_option o where o.party_id = p.id)
               from party p join changeset c on c.id = p.changeset_id
               join name n on n.entity_id = p.id and n.is_preferred
               where c.pipeline in ('fr.cdsp', 'fr.interieur')
                 and not exists (select from entity_merge m where m.entity_id = p.id)"""
        ).fetchall():
            folded = "".join(ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch))
            nuances[folded.lower().rstrip("s")].append((party, item, options))
        for members in nuances.values():
            if len(members) < 2 or len({item for _, item, _ in members if item}) > 1:
                continue
            survivor = max(members, key=lambda member: (member[1] is not None, member[2]))[0]
            for party, _, _ in members:
                if party != survivor:
                    cs.merge(party, survivor)
        for label, keys in PEOPLE.items():
            found = [
                person
                for scheme, value in keys
                for (person,) in conn.execute(
                    """select x.entity_id from external_id x where x.scheme = %s and x.value = %s
                       and not exists (select from entity_merge m where m.entity_id = x.entity_id)""",
                    [scheme, value],
                ).fetchall()
            ]
            if len(found) != len(keys):
                print(f"{label}: already merged or missing")
            for person in dict.fromkeys(found[1:]):
                if person != found[0] and person not in cs.survivors:
                    cs.merge(person, found[0])
        if "gb.tenures" not in busy:
            sitting = 0
            for winner, member in conn.execute(
                """select distinct cy.person_id, t.person_id
                   from tenure t join changeset w on w.id = t.changeset_id and w.pipeline = 'gb.tenures'
                   join contest c on c.id = t.contest_id and c.magnitude = 1
                   join election e on e.id = c.election_id and e.kind = 'by_election'
                   join contest_option o on o.contest_id = c.id
                   join candidacy cy on cy.option_id = o.id and cy.person_id is not null
                   join outcome x on x.option_id = o.id and x.kind in ('elected', 'won')
                     and (x.candidacy_id is null or x.candidacy_id = cy.id)
                   where cy.person_id <> t.person_id
                     and not exists (select from entity_merge m where m.entity_id in (cy.person_id, t.person_id))
                     and not exists (
                       select from external_id a join external_id b on b.scheme = a.scheme and b.value <> a.value
                       where a.entity_id = cy.person_id and b.entity_id = t.person_id
                         and a.scheme in ('mnis', 'wikidata', 'bioguide')
                     )
                     and not exists (
                       select from tenure a join tenure b on b.person_id = t.person_id
                         and daterange(a.from_date, a.to_date) && daterange(b.from_date, b.to_date)
                         and a.seat_id is distinct from b.seat_id
                       where a.person_id = cy.person_id
                     )"""
            ).fetchall():
                winner, member = cs.survivors.get(winner, winner), cs.survivors.get(member, member)
                if winner != member and winner not in cs.survivors:
                    cs.merge(winner, member)
                    sitting += 1
            print(f"{sitting} by-election winners joined to the member whose tenure the by-election began")
        with open(Path(__file__).with_name("identity_bioguide.tsv"), newline="") as twins:
            for twin in csv.DictReader(twins, delimiter="\t"):
                member = conn.execute(
                    """select coalesce(m.into_id, x.entity_id) from external_id x
                       left join entity_merge m on m.entity_id = x.entity_id
                       where x.scheme in ('bioguide', 'wikidata') and x.value = %s limit 1""",
                    [twin["strong"]],
                ).fetchone()
                person = UUID(twin["person"])
                target = None if member is None else cs.survivors.get(member[0], member[0])
                if (
                    target is None
                    or target == person
                    or person in cs.survivors
                    or conn.execute("select from entity_merge where entity_id = %s", [person]).fetchone() is not None
                ):
                    print(f"{twin['name']} ({twin['strong']}): already merged or missing")
                    continue
                for row in cs.rows.get("entity_merge", []):
                    absorbed = row["entity_id"]
                    if row["into_id"] == person and isinstance(absorbed, UUID):
                        row["into_id"] = target
                        cs.survivors[absorbed] = target
                        cs.merged.setdefault(str(target), []).append(str(absorbed))
                cs.merged.pop(str(person), None)
                cs.merge(person, target)
        columns = ("id", "entity_id", "text", "lang", "script", "kind", "source_id")
        with open(Path(__file__).with_name("identity_names.tsv"), newline="") as curated:
            for entry in csv.DictReader(curated, delimiter="\t"):
                stored = conn.execute(
                    """select id, entity_id, text, lang, script, kind, source_id from name
                       where entity_id = %s and lang = 'en' and valid_from is null and valid_to is null
                       order by text = %s desc, is_preferred desc, id""",
                    [entry["entity"], entry["text"]],
                ).fetchall()
                for index, row in enumerate(stored):
                    cs.add(
                        "name",
                        **dict(zip(columns, row, strict=True)),
                        is_preferred=index == 0 and row[2] == entry["text"],
                    )
                if not stored or stored[0][2] != entry["text"]:
                    cs.add(
                        "name",
                        id=None,
                        entity_id=UUID(entry["entity"]),
                        text=entry["text"],
                        lang="en",
                        script=None,
                        kind="official",
                        source_id=None,
                        is_preferred=True,
                    )
                if (county := re.fullmatch(r"(.+) \(([^)]+)\), [A-Z]{2}", entry["text"])) is None:
                    continue
                place = f"{county[1]} ({county[2]})"
                for row in conn.execute(
                    """select id, entity_id, text, lang, script, kind, source_id from name
                       where is_preferred and lang = 'en' and valid_from is null and valid_to is null
                         and strpos(text, %s) > 0 and strpos(text, %s) = 0
                         and entity_id in (select id from contest where district_area_id = %s
                                           union all select id from election where polity_id in (
                                            select polity_id from polity_territory where area_id = %s))""",
                    [county[1], place, entry["entity"], entry["entity"]],
                ).fetchall():
                    cs.add("name", **dict(zip(columns, row, strict=True)), is_preferred=False)
                    cs.add(
                        "name",
                        id=None,
                        entity_id=row[1],
                        text=row[2].replace(county[1], place, 1),
                        lang=row[3],
                        script=row[4],
                        kind=row[5],
                        source_id=row[6],
                        is_preferred=True,
                    )
        for row in conn.execute(
            """select n.id, n.entity_id, n.text, n.lang, n.script, n.kind, n.source_id from (
                 select n.*, row_number() over (
                   partition by n.entity_id, n.lang, n.script
                   order by c.pipeline = o.pipeline desc, n.recorded_from, n.id) as rank
                 from (
                   select entity_id, lang, script from name
                   where is_preferred and valid_from is null and valid_to is null
                   group by entity_id, lang, script having count(*) > 1
                 ) tied
                 join name n on n.entity_id = tied.entity_id and n.lang = tied.lang
                   and n.script is not distinct from tied.script
                 join changeset c on c.id = n.changeset_id
                 join entity e on e.id = n.entity_id join changeset o on o.id = e.changeset_id
                 where n.is_preferred and n.valid_from is null and n.valid_to is null
                   and not exists (select from entity_merge m where m.entity_id = n.entity_id)
               ) n where n.rank > 1""",
        ).fetchall():
            cs.add(
                "name",
                **dict(zip(("id", "entity_id", "text", "lang", "script", "kind", "source_id"), row, strict=True)),
                is_preferred=False,
            )
        columns = ("id", "entity_id", "text", "lang", "script", "kind", "source_id")
        staged = {row["id"] for row in cs.rows.get("name", []) if row.get("id") is not None}
        assembly = 0
        for row in conn.execute(
            """select p.id, p.entity_id, p.text, p.lang, p.script, p.kind, p.source_id,
                      array_agg(m.id order by m.recorded_from, m.id), array_agg(m.text order by m.recorded_from, m.id)
               from name p join entity e on e.id = p.entity_id and e.type = 'person'
               join name m on m.entity_id = p.entity_id and m.id <> p.id and m.lang = p.lang and m.text ~ ' '
                 and m.text <> p.text and m.valid_from is null and m.valid_to is null
               join changeset c on c.id = m.changeset_id and c.pipeline = 'gb.ni_mlas'
               where p.is_preferred and p.valid_from is null and p.valid_to is null
                 and not exists (select from entity_merge x where x.entity_id = p.entity_id)
               group by p.id""",
        ).fetchall():
            tokens = row[2].split()
            fits = {
                text: name
                for name, text in zip(row[7], row[8], strict=True)
                if len(text.split()) <= len(tokens) and text.split()[-1].lower() == tokens[-1].lower()
            }
            shortest = [text for text in fits if len(text.split()) == min((len(t.split()) for t in fits), default=0)]
            if len(shortest) != 1 or row[0] in staged or fits[shortest[0]] in staged:
                continue
            chosen = conn.execute(
                "select id, entity_id, text, lang, script, kind, source_id from name where id = %s",
                [fits[shortest[0]]],
            ).fetchone()
            assert chosen is not None
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add("name", **dict(zip(columns, chosen, strict=True)), is_preferred=True)
            assembly += 1
        print(f"{assembly} Northern Ireland Assembly members take the Assembly's own name for them")
        fuller: set[UUID] = set()
        for row in conn.execute(
            """select distinct on (p.id) p.id, p.entity_id, p.text, p.lang, p.script, p.kind, p.source_id,
                      f.id, f.entity_id, f.text, f.lang, f.script, f.kind, f.source_id
               from name p join entity e on e.id = p.entity_id and e.type = 'person'
               join name f on f.entity_id = p.entity_id and f.lang = p.lang and not f.is_preferred
                 and f.valid_from is null and f.valid_to is null and f.text ~ ' ' and f.text ilike '%% ' || p.text
               where p.is_preferred and p.text !~ ' ' and p.valid_from is null and p.valid_to is null
               order by p.id, length(f.text) desc""",
        ).fetchall():
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add("name", **dict(zip(columns, row[7:], strict=True)), is_preferred=True)
            fuller.add(row[1])
        accented = 0
        for row in conn.execute(
            """select distinct on (p.id) p.id, p.entity_id, p.text, p.lang, p.script, p.kind, p.source_id,
                      f.id, f.entity_id, f.text, f.lang, f.script, f.kind, f.source_id
               from name p join entity e on e.id = p.entity_id and e.type = 'person'
               join changeset c on c.id = p.changeset_id
               join name f on f.entity_id = p.entity_id and f.id <> p.id and f.lang = p.lang and not f.is_preferred
                 and f.script is not distinct from p.script and f.valid_from is null and f.valid_to is null
                 and f.text <> p.text and unaccent(f.text) = p.text and f.text !~ '[’‘“”ıİ]'
               join changeset w on w.id = f.changeset_id
               where p.is_preferred and p.valid_from is null and p.valid_to is null and p.text = unaccent(p.text)
                 and split_part(c.pipeline, '.', 1) in ('fr', 'gb', 'ie')
                 and split_part(w.pipeline, '.', 1) = split_part(c.pipeline, '.', 1)
                 and not exists (select from entity_merge m where m.entity_id = p.entity_id)
               order by p.id, f.recorded_from, f.id""",
        ).fetchall():
            if row[1] in fuller:
                continue
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add("name", **dict(zip(columns, row[7:], strict=True)), is_preferred=True)
            fuller.add(row[1])
            accented += 1
        print(f"{accented} preferred names take a same-polity source's accents")
        hyphenated = 0
        for row in conn.execute(
            """select p.id, p.entity_id, p.text, p.lang, p.script, p.kind, p.source_id, array_agg(distinct f.text)
               from name p join entity e on e.id = p.entity_id and e.type = 'person'
               join name f on f.entity_id = p.entity_id and f.id <> p.id and f.lang = p.lang and not f.is_preferred
                 and f.script is not distinct from p.script and f.valid_from is null and f.valid_to is null
                 and f.text ~ '-' and lower(regexp_replace(f.text, '[-'']', '', 'g')) = lower(p.text)
               where p.is_preferred and p.valid_from is null and p.valid_to is null and p.text !~ '[-''"]'
                 and not exists (select from entity_merge m where m.entity_id = p.entity_id)
               group by p.id""",
        ).fetchall():
            spellings = {
                text
                for text in row[7]
                if text != text.upper() and re.search(r"-(?![A-Z])|\"|'(?<!\bO')|'(?![A-Z])", text) is None
            }
            if row[1] in fuller or row[0] in staged or len(spellings) != 1:
                continue
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add(
                "name",
                **dict(zip(columns, row[:7], strict=True)) | {"id": None, "text": spellings.pop()},
                is_preferred=True,
            )
            fuller.add(row[1])
            hyphenated += 1
        print(f"{hyphenated} preferred names take back the hyphen a source dropped")
        recased = 0
        for row in conn.execute(
            """select p.id, p.entity_id, p.text, p.lang, p.script, p.kind, p.source_id,
                      array_agg(distinct f.text) filter (where w.pipeline = 'wikidata_people'),
                      array_agg(distinct f.text)
               from name p join entity e on e.id = p.entity_id and e.type = 'person'
               join name f on f.entity_id = p.entity_id and f.id <> p.id and lower(f.text) = lower(p.text)
                 and f.text <> p.text and f.valid_from is null and f.valid_to is null
               join changeset w on w.id = f.changeset_id
               where p.is_preferred and p.valid_from is null and p.valid_to is null
                 and p.text ~ '[^ ] ([Dd]e|[Vv]an|[Vv]on|[Ll]a) [^ ]'
                 and not exists (select from entity_merge m where m.entity_id = p.entity_id)
               group by p.id""",
        ).fetchall():
            if row[1] in fuller:
                continue
            plain = names.PARTICLE.sub(lambda match: match[0].lower(), row[2])
            spellings = {
                text
                for text in row[7] or row[8]
                if names.PARTICLE.sub(lambda match: match[0].lower(), text) == plain
                and names.PARTICLE.findall(text) != names.PARTICLE.findall(row[2])
                and (row[7] is not None or text == plain)
            }
            if len(spellings) != 1:
                continue
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add(
                "name",
                **dict(zip(columns, row[:7], strict=True)) | {"id": None, "text": spellings.pop()},
                is_preferred=True,
            )
            recased += 1
        print(f"{recased} preferred names take a particle's case from a source's own spelling")
        staged = {row["id"] for row in cs.rows.get("name", []) if row.get("id") is not None}
        initialed: set[tuple[UUID, str, str | None]] = set()
        for name, entity, text, lang, script, kind, source, pipeline in conn.execute(
            """select n.id, n.entity_id, n.text, n.lang, n.script, n.kind, n.source_id, c.pipeline from name n
               join entity e on e.id = n.entity_id and e.type = 'person'
               join changeset c on c.id = n.changeset_id
               where n.is_preferred and n.valid_from is null and n.valid_to is null
                 and (n.text ~ '(^|[[:space:]])[A-Z][[:space:]]'
                      or n.text ~* '^(the|rt|right|hon|honou?rable|rev|revd|reverend|very|mr|mrs|ms|miss|mx|dr|sir|dame|prof|professor)[.]?[[:space:]]')"""
        ).fetchall():
            if entity in fuller or name in staged:
                continue
            bare = HONORIFICS.sub("", text)
            if len(bare.split()) < 2 or (
                re.match(r"(?i)(mrs|miss)\b", text) is not None
                and (pipeline.startswith("us.") or pipeline == "identity")
            ):
                bare = text
            if (fixed := names.initials(bare)) == text:
                continue
            cs.add(
                "name",
                id=name,
                entity_id=entity,
                text=text,
                lang=lang,
                script=script,
                kind=kind,
                source_id=source,
                is_preferred=False,
            )
            if (entity, lang, script) in initialed:
                continue
            initialed.add((entity, lang, script))
            cs.add(
                "name",
                entity_id=entity,
                text=fixed,
                lang=lang,
                script=script,
                kind=kind,
                source_id=source,
                is_preferred=True,
            )
        nulled = 0
        for row in cs.rows.get("name", []):
            if row.get("is_preferred") and row.get("id") is None and names.null_placeholder(str(row["text"])):
                row["text"] = names.drop_null(str(row["text"]))
        staged = {row["id"] for row in cs.rows.get("name", []) if row.get("id") is not None}
        for row in conn.execute(
            r"""select n.id, n.entity_id, n.text, n.lang, n.script, n.kind, n.source_id from name n
                join entity e on e.id = n.entity_id and e.type = 'person'
                where n.is_preferred and n.valid_from is null and n.valid_to is null
                  and n.text ~ '(^|\s)NULL(\s|$)'
                  and not exists (select from entity_merge m where m.entity_id = n.entity_id)""",
        ).fetchall():
            if row[0] in staged or not names.null_placeholder(row[2]) or not names.drop_null(row[2]):
                continue
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add(
                "name",
                **dict(zip(columns, row[:7], strict=True)) | {"id": None, "text": names.drop_null(row[2])},
                is_preferred=True,
            )
            nulled += 1
        print(f"{nulled} preferred names lose the NULL token a source wrote for a missing part")
        staged = {row["id"] for row in cs.rows.get("name", []) if row.get("id") is not None}
        displayed = Counter()
        for row in conn.execute(
            """select n.id, n.entity_id, n.text, n.lang, n.script, n.kind, n.source_id, c.pipeline,
                      (select w.text from name w join changeset x on x.id = w.changeset_id
                       where w.entity_id = n.entity_id and x.pipeline = 'wikidata_people'
                         and lower(w.text) = lower(n.text) and w.text <> n.text limit 1)
               from name n join entity e on e.id = n.entity_id and e.type = 'person'
               join changeset c on c.id = n.changeset_id
               where n.is_preferred and n.valid_from is null and n.valid_to is null
                 and n.text ~ '[[:upper:]]{2}'
                 and not exists (select from entity_merge m where m.entity_id = n.entity_id)""",
        ).fetchall():
            if row[0] in staged or row[1] in fuller or (row[1], row[3], row[4]) in initialed:
                continue
            if (fixed := names.display(row[2], row[3], row[8])) == row[2]:
                continue
            cs.add("name", **dict(zip(columns, row[:7], strict=True)), is_preferred=False)
            cs.add("name", **dict(zip(columns, row[:7], strict=True)) | {"id": None, "text": fixed}, is_preferred=True)
            displayed[row[7]] += 1
        print(f"{displayed.total()} preferred names in capitals take mixed case: {dict(displayed.most_common())}")
        respaced = {row["id"] for row in cs.rows.get("name", []) if row.get("id") is not None}
        for row in cs.rows.get("name", []):
            if row.get("is_preferred") and row.get("id") is None:
                row["text"] = " ".join(str(row["text"]).split())
                respaced.add(row["entity_id"])
        spaced = 0
        for row in conn.execute(
            r"""select n.id, n.entity_id, n.text, n.lang, n.script, n.kind, n.source_id from name n
                where n.is_preferred and n.valid_from is null and n.valid_to is null and n.text ~ '\s\s|^\s|\s$|[^ \S]'
                  and not exists (select from entity_merge m where m.entity_id = n.entity_id)""",
        ).fetchall():
            if row[0] in respaced or row[1] in respaced:
                continue
            cs.add(
                "name",
                **dict(zip(columns, row[:7], strict=True)) | {"id": None, "text": " ".join(row[2].split())},
                is_preferred=True,
            )
            spaced += 1
        print(f"{spaced} preferred names lose doubled or stray spaces")
        for row in cs.rows.get("name", []):
            if isinstance(row.get("text"), str):
                row["text"] = row["text"].strip()
        return cs.write()
