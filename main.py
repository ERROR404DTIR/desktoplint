#!/usr/bin/env python3
"""Static validator for freedesktop .desktop launcher files."""
import argparse, configparser, json, re, sys
from pathlib import Path
VALID_TYPES={"Application","Link","Directory"}
BOOL_KEYS={"Terminal","Hidden","NoDisplay","DBusActivatable","StartupNotify","PrefersNonDefaultGPU"}
LIST_KEYS={"Categories","MimeType","Actions","OnlyShowIn","NotShowIn"}
VALID_CODES=set("fFuUdDnNickvm%")
def lint_text(text):
    issues=[]; parser=configparser.RawConfigParser(interpolation=None,strict=True); parser.optionxform=str
    try: parser.read_string(text)
    except configparser.Error as exc: return [{"severity":"error","code":"ini-parse","message":str(exc)}]
    if "Desktop Entry" not in parser: return [{"severity":"error","code":"missing-group","message":"Missing [Desktop Entry] group."}]
    entry=parser["Desktop Entry"]
    for key in ("Type","Name"):
        if not entry.get(key,"").strip(): issues.append({"severity":"error","code":"required-key","message":f"Missing required {key} key."})
    kind=entry.get("Type","")
    if kind and kind not in VALID_TYPES: issues.append({"severity":"error","code":"invalid-type","message":f"Unsupported Type: {kind}"})
    if kind=="Application":
        if not entry.get("Exec","").strip() and entry.get("DBusActivatable","false").lower()!="true":
            issues.append({"severity":"error","code":"missing-exec","message":"Application entries need Exec unless DBusActivatable=true."})
        command=entry.get("Exec","")
        for code in re.findall(r"%([A-Za-z%])",command):
            if code not in VALID_CODES: issues.append({"severity":"error","code":"bad-field-code","message":f"Unknown Exec field code %{code}."})
        if "%" in re.sub(r"%[A-Za-z%]","",command): issues.append({"severity":"error","code":"bad-percent","message":"A percent sign in Exec must start a valid field code."})
    if kind=="Link" and not entry.get("URL","").strip(): issues.append({"severity":"error","code":"missing-url","message":"Link entries need a URL key."})
    for key in BOOL_KEYS:
        value=entry.get(key)
        if value is not None and value.lower() not in {"true","false"}: issues.append({"severity":"error","code":"invalid-boolean","message":f"{key} must be true or false."})
    for key in LIST_KEYS:
        value=entry.get(key)
        if value is not None and value and not value.endswith(";"): issues.append({"severity":"warning","code":"list-terminator","message":f"{key} should end with a semicolon."})
    for section in parser.sections():
        if section.startswith("Desktop Action "):
            action=parser[section]
            if not action.get("Name","").strip(): issues.append({"severity":"error","code":"action-name","message":f"{section} has no Name."})
            if not action.get("Exec","").strip() and entry.get("DBusActivatable","false").lower()!="true": issues.append({"severity":"warning","code":"action-exec","message":f"{section} has no Exec."})
    return issues
def self_test():
    good="[Desktop Entry]\nType=Application\nName=Editor\nExec=editor %F\nTerminal=false\nCategories=Utility;\n"
    bad="[Desktop Entry]\nType=Application\nName=Broken\nExec=app %z\nTerminal=yes\n"
    assert lint_text(good)==[]
    codes={i["code"] for i in lint_text(bad)}
    assert {"bad-field-code","invalid-boolean"}<=codes
    assert lint_text("[Other]\nA=B")[0]["code"]=="missing-group"
    print("desktoplint self-test: OK")
def main():
    p=argparse.ArgumentParser(description="Check .desktop files without launching them.")
    p.add_argument("files",nargs="*"); p.add_argument("--json",action="store_true"); p.add_argument("--self-test",action="store_true")
    a=p.parse_args()
    if a.self_test: self_test(); return 0
    if not a.files: p.error("provide at least one .desktop file")
    all_issues=[]
    for name in a.files:
        try:
            issues=lint_text(Path(name).read_text(encoding="utf-8"))
            for issue in issues: issue["file"]=name
            all_issues.extend(issues)
        except OSError as exc: all_issues.append({"severity":"error","code":"read-error","file":name,"message":str(exc)})
    if a.json: print(json.dumps(all_issues,indent=2))
    else:
        for i in all_issues: print(f'{i["severity"].upper():7} {i.get("file","")} [{i["code"]}] {i["message"]}')
        print(f"{len(all_issues)} issue(s)")
    return 1 if any(i["severity"]=="error" for i in all_issues) else 0
if __name__=="__main__": raise SystemExit(main())
