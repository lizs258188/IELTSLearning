"""Fifteen starter words. Definitions and examples are original."""
from . import db, importer

# word, UK IPA, definition, synonyms(word:note), Chinese, example, root hint, confusables, cluster
SEED = [
 ("mitigate", "/ˈmɪtɪɡeɪt/", "If you mitigate a problem or its effects, you make it **less severe** or less harmful.",
  "alleviate:ease pain or difficulty|lessen:plain and general|cushion:soften an impact", "减轻；缓和",
  "Planting more trees can mitigate the heat that builds up in city centres.",
  "miti- (soft, mild) -> mitigation, unmitigated", ["militate"], "Environment"),
 ("intermittent", "/ˌɪntəˈmɪtənt/", "Something that is intermittent happens **from time to time** rather than continuously.",
  "sporadic:irregular and scattered|periodic:at regular intervals|occasional:not often", "间歇的；断断续续的",
  "Solar power is intermittent, so the grid needs a way to store energy.",
  "inter- (between) + mit- (send, let go) -> remit, transmit", ["intermediate", "interminable"], "Energy"),
 ("ubiquitous", "/juːˈbɪkwɪtəs/", "If you describe something as ubiquitous, you mean that it seems to be **everywhere**.",
  "omnipresent:formal|pervasive:spreading through|widespread:common over an area", "无处不在的",
  "Smartphones have become ubiquitous even in remote farming communities.",
  "ubique (Latin: everywhere) -> ubiquity", ["unique"], "Technology"),
 ("detrimental", "/ˌdetrɪˈmentəl/", "Something that is detrimental to something else has a **harmful** or damaging effect on it.",
  "harmful:everyday word|adverse:often with effect|damaging:causes visible harm", "有害的；不利的",
  "A lack of sleep is detrimental to students' ability to concentrate.",
  "de- (away) + trit- (rub) -> detriment, attrition", ["determined"], "Health"),
 ("proliferate", "/prəˈlɪfəreɪt/", "If things proliferate, they **increase in number** very quickly.",
  "multiply:grow in number|mushroom:appear suddenly|spread:reach more places", "激增；扩散",
  "Online courses have proliferated over the past decade.",
  "proles (offspring) + fer- (carry) -> prolific, proliferation", ["prolific"], "Technology"),
 ("sustainable", "/səˈsteɪnəbəl/", "A sustainable method can be **continued for a long time** without damaging the environment or using up resources.",
  "viable:able to work|renewable:naturally replaced|enduring:long-lasting", "可持续的",
  "Governments are looking for sustainable ways to feed growing cities.",
  "sub- (under) + ten- (hold) -> sustain, tenable, retain", ["attainable"], "Environment"),
 ("scrutinise", "/ˈskruːtɪnaɪz/", "If you scrutinise something, you **examine it very carefully**, often to find faults.",
  "examine:neutral|inspect:check officially|analyse:study the parts", "仔细审查",
  "Researchers scrutinised the data before accepting the conclusion.",
  "scrut- (search) -> scrutiny, inscrutable", ["scrupulous"], "Research"),
 ("exacerbate", "/ɪɡˈzæsəbeɪt/", "If something exacerbates a bad situation, it **makes it worse**.",
  "worsen:plain word|aggravate:add to a problem|compound:add a further difficulty", "使恶化；加剧",
  "Heavy traffic exacerbates air pollution during the winter.",
  "acerb- (bitter, harsh) -> acerbic", ["exaggerate"], "Environment"),
 ("empirical", "/ɪmˈpɪrɪkəl/", "Empirical knowledge or evidence is based on **observation or experiment** rather than theory alone.",
  "observed:seen directly|experimental:from tests|factual:based on facts", "实证的；经验主义的",
  "There is little empirical evidence to support this popular belief.",
  "en- (in) + peira (trial) -> experience, expert", ["imperial"], "Research"),
 ("discrepancy", "/dɪsˈkrepənsi/", "A discrepancy is a **difference** between two things that ought to be the same.",
  "inconsistency:does not agree|disparity:an unfair gap|mismatch:do not fit together", "差异；不一致",
  "The auditors found a discrepancy between the two sets of figures.",
  "dis- (apart) + crep- (creak, sound) -> decrepit", ["discretion"], "Research"),
 ("incentive", "/ɪnˈsentɪv/", "An incentive is something that **encourages** you to do something.",
  "motivation:inner or outer reason|inducement:offered to persuade|stimulus:causes activity", "激励；刺激",
  "Tax cuts give firms an incentive to invest in cleaner equipment.",
  "in- + cant- (sing) -> enchant, chant", ["incentivise", "initiative"], "Economy"),
 ("predominant", "/prɪˈdɒmɪnənt/", "The predominant feature of something is the **most common** or most important one.",
  "prevailing:current and widespread|principal:first in importance|dominant:strongest", "主要的；占优势的",
  "Rice remains the predominant crop in the region.",
  "pre- (before) + domin- (master) -> dominate, domain", ["preeminent"], "Economy"),
 ("alleviate", "/əˈliːvieɪt/", "If you alleviate pain or a problem, you make it **less intense** or easier to bear.",
  "mitigate:reduce the seriousness|ease:plain word|relieve:remove some of the pain", "缓解；减轻",
  "The new rail line should alleviate congestion on the motorway.",
  "lev- (light) -> elevate, levity", ["elevate"], "Health"),
 ("fluctuate", "/ˈflʌktʃueɪt/", "If something fluctuates, it **changes frequently**, going up and down.",
  "vary:differ|oscillate:swing between two points|waver:be unsteady", "波动；起伏",
  "Oil prices fluctuated sharply throughout the year.",
  "fluct- / flu- (flow) -> fluent, influx", ["fluent"], "Economy"),
 ("indigenous", "/ɪnˈdɪdʒənəs/", "Indigenous people or things **belong to the place** where they are found, rather than coming from elsewhere.",
  "native:born or growing there|aboriginal:earliest inhabitants|local:of the area", "本土的；土著的",
  "Indigenous plants usually need less water than imported ones.",
  "indi- (within) + gen- (born) -> genesis, generate", ["indigent", "ingenious"], "Environment"),
]


def payload():
    words = []
    for w, ipa, definition, syns, zh, example, root, confusable, cluster in SEED:
        words.append({
            "word": w, "phonetic": ipa, "en_definition": definition, "zh_definition": zh,
            "synonyms": [dict(zip(("word", "note"), s.split(":", 1))) for s in syns.split("|")],
            "examples": [example],
            "clues": {"root_hint": root, "confusable": confusable, "topic_cluster": cluster},
        })
    return {"source_tag": "Starter-Academic", "words": words}


def seed_once():
    with db.connect() as c:
        if c.execute("SELECT 1 FROM meta WHERE key='seeded'").fetchone():
            return
    importer.run(payload())
    with db.connect(write=True) as c:
        c.execute("INSERT OR REPLACE INTO meta VALUES('seeded','1')")
