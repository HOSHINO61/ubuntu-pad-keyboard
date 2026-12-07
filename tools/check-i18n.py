import re
import os

repo = r"D:\doubao_work\opd2413-keyboard"
impl = open(os.path.join(repo, "scripts", "pad-osk-ext", "impl.js"),
            encoding="utf-8").read()
po = open(os.path.join(repo, "po", "zh_CN.po"), encoding="utf-8").read()

used = set()
used |= set(re.findall(r"T\(\s*'([^'\\]*(?:\\.[^'\\]*)*)'\s*\)", impl))
used |= set(re.findall(r'T\(\s*"([^"\\]*(?:\\.[^"\\]*)*)"\s*\)', impl))

msgids = set(re.findall(r'^msgid "([^"\\]*(?:\\.[^"\\]*)*)"', po, re.M))

missing = sorted(u for u in used if u not in msgids)
unused = sorted(m for m in msgids if m and m not in used)

print("T() strings used :", len(used))
print("po msgids        :", len(msgids))
print()
print("MISSING from po (would show English):")
for m in missing:
    print("    ", repr(m))
print()
print("po entries no longer used in code:", len(unused))
for m in unused[:25]:
    print("    ", repr(m))
