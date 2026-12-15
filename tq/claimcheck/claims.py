"""Does a pull request claim to preserve behavior?  (Same rules as the study frame, version 2.)

classify(title, body) -> (included, tier, reason).  Tier A: the agent-written
description states that behavior is preserved ("no functional changes",
"behavior unchanged", "pure refactor").  Tier B: a refactor, cleanup, simplify
or optimise title without such a statement.  Titles that say fix, add,
implement, support or remove (a feature) are not claims of preserved behavior.
The study under research/studies/claim_check keeps its own frozen copy.
"""
import re

def agent_text(body):
    b = body if isinstance(body, str) else ''
    pairs = [(r'<!--\s*This is an auto-generated description by cubic\.\s*-->', r'<!--\s*End of auto-generated description by cubic\.\s*-->'),
             (r'<!--\s*This is an auto-generated comment: release notes by coderabbit\.ai\s*-->', r'<!--\s*end of auto-generated comment: release notes by coderabbit\.ai\s*-->'),
             (r'<!--\s*ELLIPSIS_HIDDEN\s*-->', r'<!--\s*ELLIPSIS_HIDDEN\s*-->'),
             (r'<!--\s*CURSOR_SUMMARY\s*-->', r'<!--\s*/CURSOR_SUMMARY\s*-->'),
             (r'<!--\s*greptile_comment\s*-->', r'<!--\s*/greptile_comment\s*-->'),
             (r'<!--\s*START COPILOT ORIGINAL PROMPT\s*-->', r'<!--\s*END COPILOT ORIGINAL PROMPT\s*-->')]
    for a, z in pairs:
        b = re.sub(a + r'.*?(?:' + z + r'|\Z)', ' ', b, flags=re.S | re.I)
    b = re.sub(r'#+\s*Summary by (Sourcery|CodeRabbit|cubic).*\Z', ' ', b, flags=re.S | re.I)
    b = re.sub(r'<!--\s*START COPILOT CODING AGENT TIPS\s*-->.*\Z', ' ', b, flags=re.S)
    b = re.sub(r'\*This pull request was created as a result of the following prompt.*\Z', ' ', b, flags=re.S)
    b = '\n'.join(l for l in b.split('\n') if not l.lstrip().startswith('>'))
    b = re.sub(r'<!--.*?-->', ' ', b, flags=re.S)
    return b

BEH = r'(?:behaviou?rs?|functionality|semantics|logic|outputs?|results?)'
PRESERVE = re.compile('|'.join([
    r'\bno (?:functional|behaviou?ral|behaviou?r|logic|semantic|runtime|user[- ]facing|observable) changes?\b',
    r'\b(?:without|with no|zero) (?:any )?(?:functional|behaviou?ral|behaviou?r|logic|semantic) changes?\b',
    r'\bwithout (?:chang|alter|affect|modify)(?:ing|ation to|es to) (?:the |any )?(?:existing |external |public |runtime |observable |original |current )?' + BEH + r'\b',
    BEH + r' (?:is |are |remains? |stays? |was |were |is kept |are kept )?(?:unchanged|preserved|identical|the same|intact|equivalent|unaffected)\b',
    r'\b(?:same|identical|equivalent|unchanged) ' + BEH + r'\b',
    r'\bpreserv(?:e|es|ed|ing) (?:all |the |exact )*(?:existing |original |current |public |prior )?(?:behaviou?rs?|functionality|semantics|logic|api behaviou?r)\b',
    r'\b(?:maintain|maintains|maintaining|keeps?|keeping|retains?|retaining) (?:all |the |exact )*(?:existing |original |current )?(?:behaviou?rs?|functionality|semantics)\b',
    r'\bbehaviou?r[- ]preserving\b', r'\bpure(?:ly)? (?:a )?refactor(?:ing)?\b', r'\bno logic (?:was )?changed\b',
    r'\bnon[- ]functional (?:change|refactor)', r'\bfunctionally (?:equivalent|identical|unchanged)\b',
]), re.I)
COMPAT = re.compile(r'\bbackwards?[- ]compatib(?:le|ility)\b|\b(?:no|zero) breaking changes?\b|\bnon[- ]breaking\b', re.I)
TESTPASS = re.compile('|'.join([
    r'\ball (?:of the |the )?(?:existing |unit |current |\d[\d,]* )?(?:\w+ ){0,2}tests? (?:now |still |are |continue to )?(?:pass|passed|passing|green|succeed)',
    r'\b(?:existing|unit|integration|all) tests? (?:still |now |all )?(?:pass|passed|passing)\b',
    r'\btests? (?:still )?pass(?:es|ed|ing)?\b(?! ?(?:locally )?(?:\?|fail))',
    r'\b\d[\d,]* (?:tests? )?passed\b', r'\b\d[\d,]*/\d[\d,]* (?:tests? )?pass',
]), re.I)
TESTSECTION = re.compile(r'^\s*#+\s*(?:testing|tests?|test plan|validation|verification|how to test)\b|^\s*\*\*(?:testing|test plan)', re.I | re.M)
NOTRUN = re.compile(r'\bnot run\b|\(fails?:|\bcould(?:n\'t| not) (?:be )?run\b|\btests? (?:are )?failing\b|\bfails?:', re.I)

TITLE_RE = re.compile(r"(^(refactor|perf|style|cleanup)(\(.+?\))?!?:)|\b(refactor(ing|ed)?|no (functional|behaviou?r(al)?) changes?|behaviou?r[- ]preserving|optimi[sz](e|ed|es|ation)|speed ?up|faster|clean ?up|simplif(y|ied|ies))\b", re.I)

def norm_title(t):
    t = t or ''
    t = re.sub(r'^[^\w\[(]+', '', t)                      # leading emoji/symbols
    t = re.sub(r'^(?:\[[^\]]*\]\s*)+', '', t)              # [TAGS]
    t = re.sub(r'^(?:bolt|palette|sentinel)\s*:\s*', '', t, flags=re.I)   # Jules persona prefixes
    t = re.sub(r'^(?:cursor|codex|copilot|devin|jules|claude)/', '', t, flags=re.I)  # branch-name titles
    t = re.sub(r'\s+[0-9a-f]{4}$', '', t)                  # trailing hash suffix
    return t.strip()

CONV = re.compile(r'^(\w+)(\([^)]*\))?!?:\s*', re.I)
EX_FIX = re.compile(r'\b(?:fix(?:es|ed|ing)?|bug(?:fix)?s?|hotfix|regressions?|resolve[sd]?)\b', re.I)
EX_ADD = re.compile(r'\b(?:add(?:s|ed|ing)?|implement(?:s|ed|ing)?|introduc(?:e|es|ed|ing)|support(?:s|ed|ing)?|enabl(?:e|es|ed|ing)|new|allow(?:s|ed)?)\b', re.I)
EX_REMOVE = re.compile(r'\b(?:remov(?:e|es|ed|ing)|drop(?:s|ped|ping)?|delet(?:e|es|ed|ing)|deprecat(?:e|es|ed|ing))\b', re.I)
OK_REMOVE = re.compile(r'\b(?:unused|dead|redundant|duplicated?|deprecated|obsolete|stale|unnecessary|legacy|debug|verbose|leftover|stray|dupes?)\b', re.I)
PERFWORD = re.compile(r'\b(?:optimi[sz](?:e|ed|es|ation|ing)|speed ?up|faster|performance)\b', re.I)
REFACTOR_START = re.compile(r'^(?:refactor(?:ing|ed|s)?|simplif(?:y|ied|ies)|clean ?up|tidy|extract|inline|reorgani[sz]e|restructure|modulari[sz]e|decompose|consolidate|deduplicate|dedupe|streamline|split)\b', re.I)

def classify(title, body):
    """(included, tier, reason).  Tier A: explicit agent-written preservation statement; B: refactor-type title."""
    t = norm_title(title)
    at = agent_text(body)
    explicit = bool(PRESERVE.search(claim_text(body)))
    m = CONV.match(t)
    ctype = m.group(1).lower() if m else None
    rest = t[m.end():] if m else t
    if ctype in ('feat','feature','fix','bugfix','hotfix','build','ci','test','tests','docs','revert'):
        return (False, None, f'conv type {ctype}')
    if EX_FIX.search(t): return (False, None, 'fix in title')
    if EX_ADD.search(t): return (False, None, 'add/implement/support in title')
    if EX_REMOVE.search(t) and not OK_REMOVE.search(t): return (False, None, 'removes feature')
    is_refactor_type = ctype in ('refactor','perf','style','cleanup') or bool(REFACTOR_START.search(rest))
    perf_only = bool(PERFWORD.search(t)) and not is_refactor_type and not re.search(r'refactor|simplif', t, re.I)
    if perf_only and not explicit: return (False, None, 'bare optimize title, no explicit claim')
    # cleanup used as noun / identifier (only v1 hit is cleanup, not at start)
    hits = [h.group(0).lower() for h in re.finditer(r'refactor\w*|simplif\w*|clean ?up|optimi[sz]\w*|speed ?up|faster|no (?:functional|behaviou?r\w*) changes?|behaviou?r[- ]preserving', t, re.I)]
    if hits and all(re.match(r'clean ?up', h) for h in hits) and not is_refactor_type and not explicit:
        return (False, None, 'cleanup noun')
    tier = 'A' if explicit else 'B'
    return (True, tier, 'ok')

def claims_unchanged(title, body):
    """(included, tier, reason) for one pull request on its own: the study frame's rule (a refactor-type
    title, then classify), widened to a description that states unchanged behavior outright, whatever the
    title.  classify alone assumes the title has already passed TITLE_RE."""
    title = title or ''
    explicit = bool(PRESERVE.search(claim_text(body)))
    if not explicit and not (TITLE_RE.search(title) or TITLE_RE.search(norm_title(title))):
        return (False, None, 'no refactor-type title and no statement that behavior is unchanged')
    return classify(title, body)

def claim_text(body):
    """Agent-written text without unchecked checklist items (plans are not claims)."""
    at = agent_text(body)
    return '\n'.join(l for l in at.split('\n') if not re.match(r'^\s*[-*]?\s*\[ \]', l))


def claim_snippet(body, width=220):
    """The agent-written sentence that states preservation, for reports (None when there is none)."""
    text = claim_text(body)
    match = PRESERVE.search(text)
    if not match:
        return None
    start = max(0, match.start() - width // 2)
    snippet = " ".join(text[start:match.end() + width // 2].split())
    return snippet[:width]
