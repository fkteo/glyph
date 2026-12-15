"""Built-in word lists.

All words are lowercase ASCII letters only — no capitals, digits,
apostrophes or punctuation.  ``COMMON`` is ordered roughly by how often the
words appear in everyday English; the generator uses that order to weight
sampling so generated text reads naturally.
"""

# ~1000 most common English words, roughly frequency ordered.
_COMMON = """
the of and to a in is it you that he was for on are with as his they be at one
have this from or had by not word but what some we can out other were all there
when up use your how said an each she which do their time if will way about many
then them write would like so these her long make thing see him two has look more
day could go come did number sound no most people my over know water than call
first who may down side been now find any new work part take get place made live
where after back little only round man year came show every good me give our under
name very through just form sentence great think say help low line differ turn
cause much mean before move right boy old too same tell does set three want air
well also play small end put home read hand port large spell add even land here
must big high such follow act why ask men change went light kind off need house
picture try us again animal point mother world near build self earth father head
stand own page should country found answer school grow study still learn plant
cover food sun four between state keep eye never last let thought city tree cross
farm hard start might story saw far sea draw left late run while press close night
real life few north open seem together next white children begin got walk example
ease paper group always music those both mark often letter until mile river car
feet care second book carry took science eat room friend began idea fish mountain
stop once base hear horse cut sure watch color face wood main enough plain girl
usual young ready above ever red list though feel talk bird soon body dog family
direct pose leave song measure door product black short class wind question
happen complete ship area half rock order fire south problem piece told knew pass
since top whole king space heard best hour better true during hundred five remember
step early hold west ground interest reach fast verb sing listen six table travel
less morning ten simple several vowel toward war lay against pattern slow center
love person money serve appear road map rain rule govern pull cold notice voice
unit power town fine certain fly fall lead cry dark machine note wait plan figure
star box noun field rest correct able pound done beauty drive stood contain front
teach week final gave green quick develop ocean warm free minute strong special
mind behind clear tail produce fact street inch multiply nothing course stay wheel
full force blue object decide surface deep moon island foot system busy test record
boat common gold possible plane dry wonder laugh thousand ago ran check game
shape miss brought heat snow tire bring yes distant fill east paint language
among grand ball yet wave drop heart present heavy dance engine position arm wide
sail material size vary settle speak weight general ice matter circle pair include
divide syllable felt perhaps pick sudden count square reason length represent art
subject region energy hunt probable bed brother egg ride cell believe fraction
forest sit race window store summer train sleep prove lone leg exercise wall catch
mount wish sky board joy winter sat written wild instrument kept glass grass cow
job edge sign visit past soft fun bright gas weather month million bear finish
happy hope flower clothe strange gone jump baby eight village meet root buy raise
solve metal whether push seven paragraph third shall held hair describe cook floor
either result burn hill safe cat century consider type law bit coast copy phrase
silent tall sand soil roll temperature finger industry value fight lie beat excite
natural view sense ear else quite broke case middle kill son lake moment scale loud
spring observe child straight consonant nation dictionary milk speed method organ
pay age section dress cloud surprise quiet stone tiny climb cool design poor lot
experiment bottom key iron single stick flat twenty skin smile hole trade
melody trip office receive row mouth exact symbol die least trouble shout except
wrote seed tone join suggest clean break lady yard rise bad blow oil blood touch
grew cent mix team wire cost lost brown wear garden equal sent choose fell fit flow
fair bank collect save control decimal gentle woman captain practice separate
difficult doctor please protect noon whose locate ring character insect caught
period indicate radio spoke atom human history effect electric expect crop modern
element hit student corner party supply bone rail imagine provide agree thus
capital chair danger fruit rich thick soldier process operate guess necessary sharp
wing create neighbor wash bat rather crowd corn compare poem string bell depend meat
rub tube famous dollar stream fear sight thin triangle planet hurry chief colony
clock mine tie enter major fresh search send yellow gun allow print dead spot desert
suit current lift rose continue block chart hat sell success company subtract event
particular deal swim term opposite wife shoe shoulder spread arrange camp invent
cotton born determine quart nine truck noise level chance gather shop stretch throw
shine property column molecule select wrong gray repeat require broad prepare salt
nose plural anger claim continent oxygen sugar death pretty skill women season
solution magnet silver thank branch match suffix especially fig afraid huge sister
steel discuss forward similar guide experience score apple bought led pitch coat
mass card band rope slip win dream evening condition feed tool total basic smell
valley nor double seat arrive master track parent shore division sheet substance
favor connect post spend chord fat glad original share station dad bread charge
proper bar offer segment duck instant market degree chick dear enemy
reply drink occur support speech nature range steam motion path liquid log meant
quotient teeth shell neck
"""

# ~1600 additional everyday words for larger pools.
_EXTENDED = """
ability absence absolute absorb abstract abuse academic accept access accident
account accurate achieve acid acquire across action active actor actual adapt
address adjust admire admit adopt adult advance advice affair affect afford afternoon
agency agenda agent aggressive ahead aircraft airline airport alarm album alcohol
alive alliance almost alone along already alter although amazing ambition amount
analysis ancient angle angry announce annual another anxiety anybody anyway apart
apparent appeal approach approve argue arise armor army around arrest arrow article
artist aside aspect assault assess asset assign assist assume assure attach attack
attempt attend attitude attract audience author auto autumn available average avoid
award aware away awful background badly balance balloon banner barely barrel barrier
basket battery battle beach beam bean beard beast become bedroom beef beer beginning
behave being belief belong below belt bench bend beneath benefit beside beyond bicycle
bike bill billion bind biology birth bite bitter blade blame blank blanket blast blend
bless blind blink blossom board boast body boil bold bomb bond bonus boost border bored
borrow boss bother bottle bounce bound bowl brain brake brand brave breach breakfast
breath breeze brick bride bridge brief brilliant broad broken brush bubble bucket
budget buffer bullet bundle burden bureau burst bury bush business butter button
cabin cabinet cable cage cake calm camera campaign campus canal cancel candle candy
canvas capable capture carbon career careful cargo carpet cart carve cash castle
casual catalog category cattle cave ceiling celebrate cement census ceremony chain
chalk challenge chamber champion channel chaos chapter charity charm chase cheap cheer
cheese chemical cherry chest chicken childhood chimney chip chocolate choice chorus
chronic chunk church cigar cinema circuit citizen civil claim classic clay client
cliff climate clinic closet cloth clown clue cluster coach coal coffee coin collapse
collar college colorful combat combine comfort comic command comment commit committee
community compact companion compete complain complex compose concept concern concert
conclude concrete conduct confess confident confirm conflict confuse congress connect
conscious consent consist constant construct consult consume contact content contest
context contract contrast convert convince cookie copper coral cord core cottage couch
council counter county couple courage court cousin cozy crack craft crash crazy cream
credit crew crime crisis critic crown crucial cruel cruise crumble crush crystal cube
culture cupboard curious curtain curve cushion custom cycle daily damage damp dancer
daring database dawn deadline debate debris decade decline decorate decrease defeat
defend define delay delicate deliver demand dental deny depart deposit depth deputy
derive descend deserve desire desk despite destroy detail detect device devote diagram
diamond diary diet digital dignity dinner dinosaur direction dirt disagree disaster
discount discover disease dish dismiss display distance district disturb dive divine
document domain donate donkey double doubt dough dozen draft dragon drama drastic
drawer dread drift drill drum dune during dust duty dwarf dynamic eager eagle earn
easily echo economy edit educate effort elbow elder elect elegant elephant elevator
elite embark embrace emerge emotion employ empty enable endless endorse enforce engage
enhance enjoy enormous ensure entire entry envelope episode equip erase erode error
erupt escape essay essence estate eternal evidence evil evolve exactly exam exceed
excess exchange exclude excuse execute exhaust exhibit exile exist exit exotic expand
expert explain explode explore export expose express extend extra fabric faculty fade
faint faith false fame fancy fantasy fashion fatal fault feather feature federal
fence festival fetch fever fiber fiction fierce file film filter finance fitness fixed
flag flame flash flavor flee flight float flock flood fluid focus fold folk follow
forbid forecast foreign forever forget formal format fortune forum fossil foster
fragile frame frequent friction frost frozen fuel function fund funny furnace future
gadget galaxy gallery gallop garage garlic gate gauge gaze gear genius genre gentle
genuine gesture ghost giant gift ginger giraffe glance glare glimpse globe gloom glory
glove glow glue goal goat golden goodbye gorilla gospel gossip govern gown grab grace
grade grain grant grape graph grasp grateful gravity gravel grid grief grill grip
grocery grocer guard guest guilt guitar habit half hammer handle harbor harmony harsh
harvest hawk hazard health heaven hedge height helmet hero hidden highway hint hire
hobby hockey hollow holiday honest honey honor hood hook horizon horror hospital host
hotel humble humor hunger hybrid identify idle ignore illegal illness image impact
impose improve impulse incident income increase index indoor infant inflict inform
inherit initial inject injury inmate inner innocent input inquiry insane inside
insight inspire install intact intend inside invest invite involve island issue item
ivory jacket jaguar jar jazz jealous jeans jelly jewel journey judge juice jungle
junior junk justice keen kettle keyboard kick kidney kingdom kiss kitchen kite kitten
knee knife knock label labor ladder lamp landscape lane laptop large laser later latin
launch laundry lawn lawsuit layer lazy leader leaf league lean leather lecture legal
legend leisure lemon lend lens lesson liberty library license lily limb limit linen
lion liquid literacy little lizard loan lobster local lock logic lonely loop lottery
lounge loyal lucky luggage lumber lunar lunch luxury lyrics machine magic magnetic
maid mail major mammal manage mandate mango mansion manual maple marble march margin
marine market marriage mask master matrix maximum meadow measure media medal medical
melt member memory mention mentor menu mercy merge merit merry mesh message metaphor
method middle midnight mild military mimic minimum minor miracle mirror misery
mission mistake mixture mobile model modify moment monitor monkey monster month
moral morning mosquito motor mountain mouse movie muffin mule multiple muscle museum
mushroom musical mutual myself mystery myth naive napkin narrow nasty native naval
navigate needle negative neglect nephew nerve network neutral never noble nominee
normal notable novel nuclear nurse oasis obey object oblige obscure observe obtain
obvious occasion ocean odor offense olive omit onion online opera opinion oppose
option orange orbit orchard ordinary organic orient orphan ostrich outdoor outer
output outside oval oven owner oyster pace package paddle palace palm panda panel
panic panther parade parcel parrot partner passage passion patch patient patrol
pause peace peanut pear peasant pelican penalty pencil people pepper perfect permit
person pet phone photo phrase physical piano picnic pigeon pill pilot pink pioneer
pipe pistol pizza planet plastic plate platform pledge pluck plug plunge pocket poet
polar pole police pond pony popular portion portrait possess postpone potato pottery
poverty powder practice praise predict prefer premium prevent price pride primary
prince print priority prison private prize profit program project promote proof
prosper protein proud provide public pudding pulse pumpkin punch pupil puppy purchase
purity purpose purse puzzle pyramid quality quantum quarter query quick quit quiz quote
rabbit raccoon radar rage rainbow rally ramp ranch random rapid rare rather raven
razor reaction realm rebel rebuild recall recipe reduce reflect reform refuse region
regret regular reject relax release relief remain remind remove render renew rent
reopen repair replace report rescue resemble resist resource response retire return
reunion reveal review reward rhythm ribbon rice rifle rigid ripple risk ritual rival
robot robust rocket romance roof rookie rotate rough royal rubber rude rug rumor rural
saddle sadness salad salmon salon sample satisfy sauce sausage scan scatter scene
scheme scissors scout scrap screen script scrub sculpt season second secret security
segment seminar senior sentence series service session setup shadow shaft shallow
shed shield shift shiver shock shrug shuffle sibling siege signal silent silk silly
similar simple siren sketch skate ski skull slender slice slide slight slogan slot
slush smart smooth snack snake sniff soap soccer social sock soda solar soldier solid
someone sorry source spare spark spatial spawn speak spice spider spike spirit split
sponsor spoon sport spray squad squeeze stable stadium staff stage stairs stamp stand
staple steak stem stereo stomach stool storm strategy straw street strike stuff
stumble style subject submit subway sudden suffer suggest summit sunny sunset super
supreme surge survey suspect sustain swallow swamp swap swarm sweet swift swing
symptom tackle talent target task tattoo taxi teach tenant tennis tent theme theory
thrive thumb thunder ticket tide tiger timber tired tissue title toast tobacco today
toddler token tomato tongue tonight topic torch tornado tortoise toss tourist toward
tower toy tragic transfer trap trash treat trend trial tribe trick trigger trim
trophy truly trumpet trust truth tumble tunnel turkey turtle twelve twice twin twist
typical ugly umbrella unable uncle uncover under undo unfair unfold unhappy uniform
unique universe unknown unlock upgrade uphold upon upper upset urban usage useful
useless utility vacant vacuum vague valid valve vanish vapor various vast vault vehicle
velvet vendor venture venue verify version vessel veteran viable vibrant vicious
victory video village vintage violin virtual visa visual vital vivid vocal volcano
volume vote voyage wage wagon walnut wander warfare warrior wealth weapon weasel weekend
welcome whale wheat whisper width wildlife willow window wine winner wisdom witness
wolf wonder wool worry worth wrap wreck wrestle wrist yellow youth zebra zero zone
"""

# Developer vocabulary — still plain lowercase words, no symbols.
_CODE = """
array async await binary boolean branch buffer build bundle byte cache callback class
client clone closure cluster commit compile compiler component config console const
constant container context cookie core cursor daemon data database debug decode default
delete deploy diff directory docker domain driver dynamic element encode endpoint enum
error event export extend fetch field file filter float folder fork format frame
framework function generic getter global graph hash header heap hook host import index
infer inherit init inline input instance integer interface iterate kernel keyword
lambda layer layout library lint list literal local lock logger loop macro main map
match memory merge method module mutable mutex namespace native network node null
object offset operator option output override package packet parse parser patch path
pixel plugin pointer port private process promise protocol proxy public pull push query
queue random range react record recursion reduce refactor register release remote
render repo request require resolve response return root route router runtime schema
scope script select server service session setter shell signal socket sort source
stack state static stream string struct style switch syntax system table target task
template terminal test thread throw token trace tree trigger tuple type undefined
union unit update upload value variable vector version view virtual void widget window
worker wrapper yield zip compute deque digest entropy fallback handler latency payload
pipeline replica rollback sandbox shard snapshot subnet tensor tokenize vertex
"""


def _clean(blob: str):
    seen = set()
    out = []
    for word in blob.split():
        w = word.strip().lower()
        if not w.isalpha() or not w.isascii() or w in seen:
            continue
        seen.add(w)
        out.append(w)
    return out


COMMON = _clean(_COMMON)
EXTENDED = [w for w in _clean(_EXTENDED) if w not in set(COMMON)]
CODE = _clean(_CODE)
