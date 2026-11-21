"""판매글에서 감가 대상 스크래치(본체 찍힘 포함)의 명시적인 근거를 찾습니다."""
import re


_SCRATCH = r'(?:기스|스크[래레]치|흠집|긁힘|긁힌|긁혔|긁혀|패인\s*자국|파인\s*자국)'
SURFACE_MARK = re.compile(
    rf'(?P<wear>(?:생활|미세한?|경미한?|가벼운|얕은|살짝|잔)\s*(?:잔\s*)?{_SCRATCH})'
    rf'|(?P<dent>찍힘|찍힌|찍혔|찍혀)|(?P<scratch>{_SCRATCH})')
OTHER_SURFACE_MARK = re.compile(r'까짐|눌림|패임|파임|긁[히혔힌]|외관\s*손상|scratch|dent\b', re.I)
_SEVERE = re.compile(r'깊[은게이]|큰|심한|굵은|선명한|뚜렷한|눈에\s*(?:띄|띌)')
_PART = re.compile(r'본체|기기|테두리|모서리|프레임|액정|화면|후면|뒷면|앞면|옆면|전면|측면|단자|렌즈|카메라|하단|상단')
_PHOTO = re.compile(r'(?:사진|영상)(?:이|은|도)?\s*(?:아주\s*|정말\s*)?(?:잘|안|선명하게|정상적으로)\s*$')
_ACCESSORY = re.compile(r'(?:케이스|필름지?|강화\s*유리|박스|포장)(?:에만|에는|에도|에|만|의|는|은|이|가|쪽)?'
                        r'\s*(?:표면|테두리|모서리)?(?:에|만)?\s*(?:난|생긴|있는|약간의|큰|작은|미세한|심한|살짝)?'
                        r'\s*[(：:]?\s*$')
_UNCERTAIN = re.compile(r'[있없]을(?:수|지도|까)|[있없](?:는지|나요|다면|으면|어도|는듯|는(?:것|거)같)|거의없|잘모르|미확인|확인불가|'
                        r'확인(?:이|하기)?어려|확인(?:하지)?못|는지모|여부|없(?:지(?:는)?|진)않|'
                        r'[있없](?:는건|는것은)아|있(?:지는|진)않')
_NEGATIVE = re.compile(r'^(?:(?:이나|나|[,/·]|및)(?:까짐|이나감|수리이력|파손))*'
                       r'(?:이런[거건]|이|가|은|는|도|조차|하나도?|같은건|등|자국|부분|흔적|곳|데|건|따로|전혀|일절|일체|아예){0,8}'
                       r'(?:없|무|안보|보이지않|[x×]+(?![a-z]))')
_QUALIFIERS = (r'(?:이|가|은|는|을|를|도|만|들|자국|곳|부분|정도|가량|군데|개|하나|한|두|몇|[0-9]|'
               r'소량|조금|약간|살짝|작게|여러|정말|미세하게){0,8}')
_POSITIVE = re.compile(r'^' + _QUALIFIERS + r'(?:있|존재|생겼|보[이여]|남아|외에|제외|빼면|뿐|예요|입니다|[o○](?![a-z]))')
_COUNT = re.compile(r'하나|(?:한|두|몇|[0-9]+)(?:개|곳|군데)')
_LIST_JOIN = re.compile(r'(?:[\s,·/&+?와과]|이나|나|랑|및|하고)*')


def _mark_state(kind, word, before, after):
    """한 표현이 가리키는 대상과 바로 이어지는 서술을 확인합니다."""
    tail = re.sub(r'\s+', '', after).lower()
    if (_ACCESSORY.search(before) or (kind == 'dent' and _PHOTO.search(before))
            or re.match(r'^(?:방지|예방|보호용|에약하|있는케이스)', tail)
            or re.search(r'예전\s*(?:폰|기기|제품)', before)):
        return 'outside'
    # "기스? 생활기스? 전혀 없음"은 질문 직후 판매자가 직접 답한 문장입니다.
    if tail.startswith('?') and _NEGATIVE.match(tail.lstrip('?')):
        tail = tail.lstrip('?')
    if ('?' in tail or _UNCERTAIN.search(tail)
            or re.search(r'있었|(?:때문에|있어서|으로).*(?:교체|수리)(?:했|완료|받)', tail)
            or re.search(r'있는(?:폰|제품|기기).*(?:구매|삽니다)', tail)):
        return 'uncertain'
    if _NEGATIVE.match(tail) or re.search(r'무\s*$', before) or (
            word.endswith(('혔', '혀')) and re.search(r'안\s*$', before)):
        return 'negative'
    # "충전단자 부분 찍힘", "모서리 찍힘 하나"처럼 서술어가 생략된 상태 설명.
    shorthand = re.fullmatch(_QUALIFIERS + r'(?:\(?사진(?:참고|참조|첨부)\)?)?[():!*,-]*', tail)
    location_note = shorthand and (_PART.search(before) or '하자:' in before.replace(' ', '')
                                   or tail.startswith('만') or _COUNT.search(tail))
    severe = _SEVERE.search(before[-12:]) or re.match(r'^.{0,4}(?:깊|심해|심합|심하)', tail)
    if not (_POSITIVE.match(tail) or location_note or word.endswith(('혔', '혀')) or severe):
        return 'unspecified'
    if kind == 'wear' and not severe:
        return 'wear'
    return 'dent' if kind == 'dent' else 'scratch'


def scratch_decision(source, validated):
    """명확한 원문은 새 분석/재계산에 똑같이 적용하고 나머지는 검증된 모델 판단을 사용합니다."""
    facts = {}
    for line in re.findall(r'[^.!。;\n]+', source):
        quote = line.strip()
        marks = list(SURFACE_MARK.finditer(quote))
        first = 0
        for index, mark in enumerate(marks):
            end = marks[index + 1].start() if index + 1 < len(marks) else len(quote)
            after = quote[mark.end():end]
            # "기스, 찍힘 없습니다"처럼 병렬인 단어에는 같은 대상과 서술어가 걸립니다.
            if index + 1 < len(marks) and _LIST_JOIN.fullmatch(after):
                continue
            before = quote[marks[first - 1].end() if first else 0:marks[first].start()]
            for member in marks[first:index + 1]:
                state = _mark_state(member.lastgroup, member.group(), before, after)
                facts.setdefault(state, quote)
            first = index + 1

    if 'dent' in facts:
        return 'present', facts['dent'], '기기 본체의 찍힘이 명시되어 스크래치 항목에 포함'
    if 'scratch' in facts:
        return 'present', facts['scratch'], '생활 기스 이외의 긁힘·흠집이 명시됨'
    if 'uncertain' in facts:
        return 'unknown', facts['uncertain'], '외관 손상의 현재 상태가 불명확함'
    if 'wear' in facts:
        if 'unspecified' in facts:
            return 'unknown', facts['unspecified'], '생활 기스 외에 언급된 외관 손상의 상태가 불명확함'
        return 'absent', facts['wear'], '일상 사용감인 생활 기스만 확인되어 스크래치 감가 대상에서 제외'
    if 'negative' in facts and 'unspecified' not in facts:
        return 'absent', facts['negative'], '외관 손상이 없다는 원문 근거'
    if facts.keys() == {'outside'} and not OTHER_SURFACE_MARK.search(source):
        return 'unmentioned', None, None
    return validated['presence'], validated['evidence'], validated['reason']
