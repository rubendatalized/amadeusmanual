import re 
text = '''
** AMADEUS SCHEDULES - SN ** NQN NEUQUEN.ARNE                 77 TH 21MAY 0000
 1  *JA3161  A9 B9 C9 D9 E9 F9 G9 /EZE   NQN    0500    0659  E0/321       1:59
             H9 I9 J9 K9 L9 M9 N9 O9 P9 Q9 R9 SS T9 W9 X9 U7
'''

valid_lines = re.findall("\w{1,}\s*\d{3,4}\s*A[0-9S]\s.*\n.*",text)
for l in valid_lines:

    patron_terminal_1 = r'\b([A-Z]{3})\s*\d\s*([A-Z]{3})\b'
    replacement_1 = r'\1 \2'
    l = re.sub(patron_terminal_1,replacement_1,l)

    patron_terminal_2 = r'\b([A-Z]{3}\s+[A-Z]{3}\s+)\d(\b)'
    l = re.sub(patron_terminal_2, replacement_1, l)

    patron_terminal_3 = r'\b([A-Z]{3}\s+[A-Z]{3}\s+)A(\b)'
    l = re.sub(patron_terminal_3, replacement_1, l)

    carrierjoined = re.findall(r"[a-zA-Z]{2}\d{3,}",l)
    for c in carrierjoined:
        l = l.replace(c,c[:2]+" "+c[2:])
    errors = re.findall(r"\d{1,}\+\d{1,}",l)
    for e in errors:
        l = l.replace(e,e+" ")

    parts = l.split("\n")
    p1 = " ".join(parts[0].strip().split()).split()
    p2 = " ".join(parts[1].strip().split()).split()
    letters = p1[2:9]+p2
    carrier = p1[0]
    fnumber = p1[1]
    depart = p1[9].strip("/")
    arrival = p1[10]
    ini_hour = p1[11]
    fin_hour = p1[12]
    code = p1[13]
    try:
        duration = p1[14]
    except:
        duration = ""

    print(parts)
    print(p1)
    print(p2)