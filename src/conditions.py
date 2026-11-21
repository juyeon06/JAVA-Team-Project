"""하자 미기재와, 판매자가 언급했지만 상태를 확정할 수 없는 경우를 구분합니다."""
import re

from .scratch import OTHER_SURFACE_MARK, SURFACE_MARK


UNMENTIONED_REASON = '제목·본문에 해당 하자 미기재로 없음 처리'
PARTS = {
    'screen_damage': r'액정|화면|디스플레이|스크린|패널|터치|screen|display',
    'camera_damage': r'카메라|렌즈|초점|camera|lens',
}
_PART = re.compile('|'.join(f'(?P<{kind}>{terms})' for kind, terms in PARTS.items()), re.I)
_PART_LIST = re.compile(r'(?:[\s,·/&]|와|과|이나|나|및|이랑|하고)*')
_ACCESSORY = re.compile(r'(?:액정|화면|디스플레이|카메라(?:\s*렌즈)?|렌즈)\s*(?:보호\s*)?(?:필름|가드|커버|프로텍터)')
_CONDITION = re.compile(
    r'파손|깨[졌져진짐질지]|갈라|금(?:이|은|간|\s*갔|\s*가)|실금|균열|고장|손상|먹통|불량|이상|문제|'
    r'교체|수리|불가|여부|미확인|불명|모르|몰라|(?:상태|작동|정상).{0,5}[?？]|확인.{0,8}(?:못|어렵|안)|'
    r'작동.{0,6}(?:안|불|못|않)|'
    r'안\s*(?:켜|되|돼|됨|잡|나[오와]|먹|들어)|(?:작동|켜지|되지|나오지)\s*(?:하지\s*)?않|'
    r'뿌[옇연]|흐[릿리려]|흔들|떨[려리림]|이물|묻어|crack|broken|damage|fault|work|unsure|not sure', re.I)
_SYMPTOMS = {
    'screen_damage': re.compile(r'번인|(?:초록|녹색|세로|가로)\s*줄|검은\s*(?:점|멍)|화면\s*깜[박빡]'),
    'camera_damage': re.compile(r'핀\s*나감|(?:사진|영상|촬영)(?:이|에|은|이\s*자꾸)?\s*(?:뿌[옇연]|흐[릿리려]|불량|안\s*[되돼됨])'),
}
_BEFORE_PART = re.compile(r'(?:금\s*간|깨진|깨졌던|갈라진|파손된|고장\s*난|손상된|cracked|broken)\s*$', re.I)
_CLEAR_NORMAL = re.compile(r'(?:정상(?:적으로)?|잘)\s*작동(?!\s*(?:하(?:지|는지)|안|불|못|않|이\s*안|[?？]))|'
                           r'(?:문제|이상|파손|균열|고장)(?:이|가|은|는)?\s*(?:전혀\s*)?'
                           r'없(?:습니다|어요|음|고|으며|어(?=\s)|다(?=[.!\s]|$))')
_ABSENCE = {
    kind: re.compile(rf'(?:{terms})\s*(?:이|가|은|는|에)?\s*(?:{_CLEAR_NORMAL.pattern})', re.I)
    for kind, terms in PARTS.items()
}
_DAMAGE = {
    kind: re.compile(rf'(?:{terms})\s*(?:이|가|은|는|에)?\s*'
                     r'(?:(?:파손|깨짐|균열|고장|먹통|불량)(?:입니다|이에요|이\s*있(?:어요|습니다))?'
                     r'|깨졌(?:어요|습니다)|깨져\s*있(?:어요|습니다))(?=\s*(?:$|[)\],.!]))', re.I)
    for kind, terms in PARTS.items()
}
_NOT_CURRENT = re.compile(r'없|아니|아닙|아닌|않|과거|예전|이력|가정|경우|다면|일\s*수|인지|여부|같|'
                          r'미확인|모르|몰라|방지|보험|보장|면책|[?？]|(?:수리|교체)\s*(?:완료|했|받|후|해서)')


def mentions_condition(kind, source):
    if kind == 'scratch':
        return bool(SURFACE_MARK.search(source) or OTHER_SURFACE_MARK.search(source))
    if _SYMPTOMS[kind].search(source):
        return True
    text = _ACCESSORY.sub(' ', source)
    for clause in re.split(r'[\n.!;。]', text):
        # 병렬인 '액정과 카메라'는 서술어를 공유합니다. '무음 카메라' 같은 사양은 단독으로 하자 언급이 아닙니다.
        parts = list(_PART.finditer(clause))
        group = set()
        for index, part in enumerate(parts):
            if part.lastgroup == kind and _BEFORE_PART.search(clause[:part.start()]):
                return True
            group.add(part.lastgroup)
            end = parts[index + 1].start() if index + 1 < len(parts) else len(clause)
            tail = clause[part.end():end]
            if index + 1 < len(parts) and _PART_LIST.fullmatch(tail):
                continue
            if kind in group and _CONDITION.search(_CLEAR_NORMAL.sub(' ', tail[:40])):
                return True
            group.clear()
    return False


def declared_absence(kind, source):
    match = _ABSENCE[kind].search(source)
    return match.group() if match else None


def declared_damage(kind, source):
    """'액정파손입니다'처럼 현재 파손을 직접 표시한 원문만 누락된 모델 근거로 복원합니다."""
    if re.search(r'(?:교체|수리)(?:를)?\s*(?:했|완료|받았|받고|받아|후|하였|해서\s*(?:현재|지금|정상))', source):
        return None
    for line in re.split(r'[\n.!;。]|(?<=없고)\s+|(?<=지만)\s+', source):
        if not _NOT_CURRENT.search(line):
            match = _DAMAGE[kind].search(line)
            if match:
                return match.group()
    return None
