import sys, re, json
from collections import deque

import re
CLOCK={12:(0,1),1:(1,1),2:(1,1),3:(1,0),4:(1,-1),5:(1,-1),6:(0,-1),7:(-1,-1),8:(-1,-1),9:(-1,0),10:(-1,1),11:(-1,1)}
def vec(t):
    m=re.search(r"between (\d+) and (\d+)",t) or re.search(r"(\d+) o'clock",t) or re.search(r"(\d+):00",t) or re.search(r"the (\d+) position",t)
    if m: return CLOCK[int(m.group(1))]
    h=v=0
    if re.search(r"\b(left|west|lefthand)\b",t): h-=1
    if re.search(r"\b(right|east|righthand)\b",t): h+=1
    if re.search(r"\b(above|top|upper|over|north|up)\b",t.replace('over there','')): v+=1
    if re.search(r"\b(below|bottom|lower|under|down|south)\b",t): v-=1
    return (h,v)
def heur(t):
    # t uses X,Y placeholders; return vector of X relative to Y
    t=t.replace('’',"'")
    m=re.match(r"If (X|Y) is the center of a clock face, (X|Y) is located (.*)",t)
    if m:
        d=vec(m.group(3)); return d if m.group(2)=='X' else (-d[0],-d[1])
    m=re.match(r"(?:The objects? )?(X|Y) (?:and (X|Y) are (?:both )?there|is (?:over )?there)[\.,]? (?:and |with |The object )?(.*)",t)
    if m:
        rest=m.group(3); s=re.match(r"(?:the object )?(X|Y)\b(.*)",rest)
        if s:
            d=vec(s.group(2).split(' and ')[0] if ' and Y' in s.group(2) or ' and X' in s.group(2) else s.group(2))
            return d if s.group(1)=='X' else (-d[0],-d[1])
    m=re.match(r"(?:The objects? )?X and Y are [^,]*?(?:with|, and) (?:the object )?(X|Y) (.*)",t)
    if m:
        rest=m.group(2); rest=re.split(r" and (?:X|Y)",rest)[0]
        d=vec(rest); return d if m.group(1)=='X' else (-d[0],-d[1])
    m=re.match(r"(.*?)X is (.*?) and Y is (.*)",t)
    if m and 'Y' not in m.group(2):
        return vec(m.group(2))
    return vec(t)

NAMES = {(0, 1): 'above', (0, -1): 'below', (-1, 0): 'left', (1, 0): 'right',
         (-1, 1): 'upper-left', (1, 1): 'upper-right', (-1, -1): 'lower-left', (1, -1): 'lower-right'}
VEC = {v: k for k, v in NAMES.items()}

# Sentence templates (first label = X, second = Y) -> direction of X relative to Y.
TEMPLATES = {
    'X and Y are next to each other with Y at the bottom X on the top.': 'above',
    'The object X is positioned directly above the object Y.': 'above',
    'X and Y are both there with the object X above the object Y.': 'above',
    'X and Y are both there with the object Y below the object X.': 'above',
    'X and Y are in a vertical line with X on top.': 'above',
    'X and Y are in a vertical line with Y below X.': 'above',
    'X and Y are next to each other with X on the top and Y at the bottom.': 'above',
    'X and Y are parallel, and X is on top of Y.': 'above',
    'X and Y are parallel, and X is over Y.': 'above',
    'X and Y are parallel, and Y is below X.': 'above',
    'X and Y are side by side with X on the top and Y at the bottom.': 'above',
    'X and Y are side by side with Y at the bottom and X on the top.': 'above',
    'X and Y are vertical and X is above Y.': 'above',
    'X is above Y with a small gap between them.': 'above',
    'X is above Y.': 'above',
    "X is at Y's 12 o'clock.": 'above',
    "X is at the 12 o'clock position relative to Y.": 'above',
    'X is directly above Y.': 'above',
    'X is on the same vertical plane directly above Y.': 'above',
    'X is on the top and Y is at the bottom.': 'above',
    'X is on the top of Y and is on the same vertical plane.': 'above',
    'X is on the top side to Y.': 'above',
    'X is on top of Y.': 'above',
    'X is over Y.': 'above',
    'X is over there and Y is at the bottom of it.': 'above',
    'X is over there and Y is directly below it.': 'above',
    'X is over there with Y below.': 'above',
    'X is placed on the top of Y.': 'above',
    'X is positioned above Y.': 'above',
    'X is sitting at the 12:00 position to Y.': 'above',
    'X is sitting at the top position to Y.': 'above',
    'X is to the top of Y vertically.': 'above',
    'X presents over Y.': 'above',
    'The object X is positioned directly below the object Y.': 'below',
    'X and Y are parallel, and X is under Y.': 'below',
    'X and Y are vertical and X is below Y.': 'below',
    "X is at Y's 6 o'clock.": 'below',
    "X is at the 6 o'clock position relative to Y.": 'below',
    'X is at the bottom and Y is on the top.': 'below',
    'X is at the bottom of Y and is on the same vertical plane.': 'below',
    'X is at the bottom of Y vertically.': 'below',
    'X is at the bottom of Y.': 'below',
    'X is at the lower side of Y.': 'below',
    'X is below Y with a small gap between them.': 'below',
    'X is below Y.': 'below',
    'X is directly below Y.': 'below',
    'X is on the same vertical plane directly below Y.': 'below',
    'X is over there and Y is directly above it.': 'below',
    'X is over there and Y is on the top of it.': 'below',
    'X is over there with Y above.': 'below',
    'X is placed at the bottom of Y.': 'below',
    'X is positioned below Y.': 'below',
    'X is sitting at the 6:00 position to Y.': 'below',
    'X is sitting at the lower position to Y.': 'below',
    'X is under Y.': 'below',
    'X presents below Y.': 'below',
    'The object labeled X is positioned to the left of the object labeled Y.': 'left',
    'X and Y are both there with the object X is to the left of object Y.': 'left',
    'X and Y are both there with the object Y is to the right of object X.': 'left',
    'X and Y are horizontal and X is to the left of Y.': 'left',
    'X and Y are in a horizontal line with X on the left.': 'left',
    'X and Y are in a horizontal line with Y on the right.': 'left',
    'X and Y are next to each other with X on the left and Y on the right.': 'left',
    'X and Y are next to each other with Y on the right and X on the left.': 'left',
    'X and Y are parallel, and X is to the left of Y.': 'left',
    'X and Y are parallel, and X on the left of Y.': 'left',
    'X and Y are parallel, and Y is to the right of X.': 'left',
    'X and Y are parallel, and Y on the right of X.': 'left',
    'X and Y are side by side with X to the left and Y to the right.': 'left',
    "X is at Y's 9 o'clock.": 'left',
    "X is at the 9 o'clock position relative to Y.": 'left',
    'X is on the left and Y is on the right.': 'left',
    'X is on the left side to Y.': 'left',
    'X is on the same horizontal plane directly left to Y.': 'left',
    'X is over there and Y is on the right of it.': 'left',
    'X is over there and Y is on the right.': 'left',
    'X is placed in the left direction of Y.': 'left',
    'X is positioned left to Y.': 'left',
    'X is sitting at the 9:00 position of Y.': 'left',
    'X is sitting in the left direction of Y.': 'left',
    'X is to the left of Y and is on the same horizontal plane.': 'left',
    'X is to the left of Y horizontally.': 'left',
    'X is to the left of Y with a small gap between them.': 'left',
    'X is to the left of Y.': 'left',
    'X presents left to Y.': 'left',
    'If X is the center of a clock face, Y is located between 1 and 2.': 'lower-left',
    'Object X is below object Y and to the left of it, too.': 'lower-left',
    'The object X is lower and slightly to the left of the object Y.': 'lower-left',
    'The object X is positioned below and to the left of the object Y.': 'lower-left',
    'The objects X and Y are over there. The object X is lower and slightly to the left of the object Y.': 'lower-left',
    'X is at a 45 degree angle to Y, in the lower lefthand corner.': 'lower-left',
    'X is below Y and to the left of Y.': 'lower-left',
    "X is below Y at 7 o'clock.": 'lower-left',
    'X is below and to the left of Y.': 'lower-left',
    'X is diagonally below Y to the left at a 45 degree angle.': 'lower-left',
    'X is diagonally left and below Y.': 'lower-left',
    'X is diagonally to the bottom left of Y.': 'lower-left',
    'X is directly south west of Y.': 'lower-left',
    'X is lower left to Y.': 'lower-left',
    'X is on the left side of and below Y.': 'lower-left',
    'X is on the lower left of Y.': 'lower-left',
    'X is placed at the lower left of Y.': 'lower-left',
    'X is positioned below Y and to the left.': 'lower-left',
    'X is positioned down and to the left of Y.': 'lower-left',
    'X is positioned in the lower left corner of Y.': 'lower-left',
    'X is sitting at the lower left position to Y.': 'lower-left',
    'X is south west of Y.': 'lower-left',
    'X is there and Y is at the 2 position of a clock face.': 'lower-left',
    'X is to the bottom left of Y.': 'lower-left',
    'X is to the bottom-left of Y.': 'lower-left',
    'X is to the left of Y and below Y at approximately a 45 degree angle.': 'lower-left',
    'X presents lower left to Y.': 'lower-left',
    'If X is the center of a clock face, Y is located between 10 and 11.': 'lower-right',
    'Object X is below object Y and to the right of it, too.': 'lower-right',
    'The object X and Y are there. The object X is below and slightly to the right of the object Y.': 'lower-right',
    'The object X and Y are there. The object Y is above and slightly to the left of the object X.': 'lower-right',
    'The object X is lower and slightly to the right of the object Y.': 'lower-right',
    'The object X is positioned below and to the right of the object Y.': 'lower-right',
    'X is at a 45 degree angle to Y, in the lower righthand corner.': 'lower-right',
    'X is below Y and to the right of Y.': 'lower-right',
    "X is below Y at 4 o'clock.": 'lower-right',
    'X is below and to the right of Y.': 'lower-right',
    'X is diagonally below Y to the right at a 45 degree angle.': 'lower-right',
    'X is diagonally right and below Y.': 'lower-right',
    'X is diagonally to the bottom right of Y.': 'lower-right',
    'X is directly south east of Y.': 'lower-right',
    'X is lower right of Y.': 'lower-right',
    'X is on the lower right of Y.': 'lower-right',
    'X is on the right side and below Y.': 'lower-right',
    'X is placed at the lower right of Y.': 'lower-right',
    'X is positioned below Y and to the right.': 'lower-right',
    'X is positioned below and to the right of Y.': 'lower-right',
    'X is positioned in the lower right corner of Y.': 'lower-right',
    'X is sitting at the lower right position to Y.': 'lower-right',
    'X is south east of Y.': 'lower-right',
    'X is there and Y is at the 10 position of a clock face.': 'lower-right',
    'X is to the bottom right of Y.': 'lower-right',
    'X is to the bottom-right of Y.': 'lower-right',
    'X is to the right and below Y at an angle of about 45 degrees.': 'lower-right',
    'X presents lower right to Y.': 'lower-right',
    'The object labeled X is positioned to the right of the object labeled Y.': 'right',
    'X and Y are horizontal and Y is to the right of X.': 'left',
    'X and Y are side by side with X to the right and Y to the left.': 'right',
    "X is at Y's 3 o'clock.": 'right',
    "X is at the 3 o'clock position relative to Y.": 'right',
    'X is on the right and Y is on the left.': 'right',
    'X is on the right side to Y.': 'right',
    'X is on the same horizontal plane directly right to Y.': 'right',
    'X is over there and Y is on the left of it.': 'right',
    'X is over there and Y is on the left.': 'right',
    'X is placed in the right direction of Y.': 'right',
    'X is positioned right to Y.': 'right',
    'X is sitting at the 3:00 position to Y.': 'right',
    'X is sitting in the right direction of Y.': 'right',
    'X is to the right of Y and is on the same horizontal plane.': 'right',
    'X is to the right of Y horizontally.': 'right',
    'X is to the right of Y with a small gap between them.': 'right',
    'X is to the right of Y.': 'right',
    'X presents right to Y.': 'right',
    'If X is the center of a clock face, Y is located between 4 and 5.': 'upper-left',
    'Object X is above object Y and to the left of it, too.': 'upper-left',
    'The object X is positioned above and to the left of object Y.': 'upper-left',
    'The object X is upper and slightly to the left of the object Y.': 'upper-left',
    'X is above Y and to the left of Y.': 'upper-left',
    "X is above Y at 10 o'clock.": 'upper-left',
    'X is above and to the left of Y.': 'upper-left',
    'X is at a 45 degree angle to Y, in the upper lefthand corner.': 'upper-left',
    'X is diagonally above Y to the left at a 45 degree angle.': 'upper-left',
    'X is diagonally left and above Y.': 'upper-left',
    'X is diagonally to the upper left of Y.': 'upper-left',
    'X is directly north west of Y.': 'upper-left',
    'X is north west of Y.': 'upper-left',
    'X is on the left side and above Y.': 'upper-left',
    'X is placed at the upper left of Y.': 'upper-left',
    'X is positioned above Y and to the left.': 'upper-left',
    'X is positioned above and to the left of Y.': 'upper-left',
    'X is positioned in the top left corner of Y.': 'upper-left',
    'X is sitting at the upper left position to Y.': 'upper-left',
    'X is slightly off center to the top left and Y is slightly off center to the bottom right.': 'upper-left',
    'X is there and Y is at the 5 position of a clock face.': 'upper-left',
    'X is to the left and above Y at an angle of about 45 degrees.': 'upper-left',
    'X is to the top-left of Y.': 'upper-left',
    'X is to the upper left of Y.': 'upper-left',
    'X is upper left of Y.': 'upper-left',
    'X presents upper left to Y.': 'upper-left',
    'If X is the center of a clock face, Y is located between 7 and 8.': 'upper-right',
    'Object X is above object Y and to the right of it, too.': 'upper-right',
    'The object X is positioned above and to the right of the object Y.': 'upper-right',
    'The object X is upper and slightly to the right of the object Y.': 'upper-right',
    'The objects X and Y are over there. The object X is above and slightly to the right of the object Y.': 'upper-right',
    'X is above Y and to the right of Y.': 'upper-right',
    "X is above Y at 2 o'clock.": 'upper-right',
    'X is above and to the right of Y.': 'upper-right',
    'X is at a 45 degree angle to Y, in the upper righthand corner.': 'upper-right',
    'X is diagonally above Y to the right at a 45 degree.': 'upper-right',
    'X is diagonally right and above Y.': 'upper-right',
    'X is diagonally to the upper right of Y.': 'upper-right',
    'X is directly north east of Y.': 'upper-right',
    'X is north east of Y.': 'upper-right',
    'X is on the right side and top of Y.': 'upper-right',
    'X is on the upper right of Y.': 'upper-right',
    'X is placed at the upper right of Y.': 'upper-right',
    'X is positioned above Y and to the right.': 'upper-right',
    'X is positioned in the top right corner of Y.': 'upper-right',
    'X is positioned up and to the right of Y.': 'upper-right',
    'X is sitting at the upper right position to Y.': 'upper-right',
    'X is there and Y is at the 8 position of a clock face.': 'upper-right',
    'X is to the right and above Y at an angle of about 45 degrees.': 'upper-right',
    'X is to the top right of Y.': 'upper-right',
    'X is to the top-right of Y.': 'upper-right',
    'X is upper right to Y.': 'upper-right',
    'X presents upper right to Y.': 'upper-right',
}

LABEL = re.compile(r"\b[A-Z]{2,4}\b")


def parse(sentence):
    labs = []
    for x in LABEL.findall(sentence):
        if x not in labs:
            labs.append(x)
    if len(labs) != 2:
        return None
    m = {labs[0]: 'X', labs[1]: 'Y'}
    t = LABEL.sub(lambda mm: m[mm.group(0)], sentence).replace('\u2019', "'").strip()
    t = re.sub(r"\s+", " ", t)
    if t in TEMPLATES:
        v = VEC[TEMPLATES[t]]
    else:
        v = heur(t)
        if v == (0, 0):
            return None
    return labs[0], labs[1], v


def solve(text):
    q = re.search(r"label ([A-Z]{2,4}) from the label ([A-Z]{2,4})", text)
    a, b = q.group(1), q.group(2)
    story = text[:q.start()]
    if '"lower-right".' in story:
        story = story.split('"lower-right".', 1)[1]
    adj = {}
    for line in story.split('\n'):
        line = line.strip()
        if not line or LABEL.search(line) is None:
            continue
        r = parse(line)
        if r is None:
            continue
        x, y, (dx, dy) = r
        adj.setdefault(y, []).append((x, dx, dy))
        adj.setdefault(x, []).append((y, -dx, -dy))
    pos = {b: (0, 0)}
    dq = deque([b])
    while dq:
        u = dq.popleft()
        ux, uy = pos[u]
        for w, dx, dy in adj.get(u, []):
            if w not in pos:
                pos[w] = (ux + dx, uy + dy)
                dq.append(w)
    if a not in pos:
        return 'left'
    x, y = pos[a]
    sx = (x > 0) - (x < 0)
    sy = (y > 0) - (y < 0)
    return NAMES.get((sx, sy), 'above')


def main():
    text = sys.stdin.read()
    print(json.dumps(solve(text)))


if __name__ == '__main__':
    main()
