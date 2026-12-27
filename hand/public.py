"""Eight public pages made for practising test automation, three jobs each with memory; invented data only. The first four were used while the hand was being fixed, the last four were not.
python public.py ../results/public.jsonl [page ...]        needs LLM_API_KEY and the internet"""
import json, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hand import Hand, Book
R=lambda names,*rows:[dict(zip(names,r)) for r in rows]; LOGIN=("username","password")
PAGES={"selenium":("https://www.selenium.dev/selenium/web/web-form.html","Fill in the web form with the values below and submit it.",R(("text input","textarea","dropdown (select)"),("harbour","blue door","Two"),("lantern","north gate","Three"),("meadow","left shelf","One")),["Received!"]*3),
"login":("https://the-internet.herokuapp.com/login","Log in with the values below.",R(LOGIN,("tomsmith","SuperSecretPassword!"),("nobody","wrong one"),("tomsmith","SuperSecretPassword!")),["You logged into","Your username is invalid","You logged into"]),
"dropdown":("https://the-internet.herokuapp.com/dropdown","Choose the option below in the dropdown list.",R(("option",),("Option 1",),("Option 2",),("Option 1",)),["Dropdown List"]*3),
"textbox":("https://demoqa.com/text-box","Fill in the form with the values below and submit it.",R(("full name","email","current address","permanent address"),("Ada Test","ada@example.com","1 Sample Road","2 Sample Road"),("Bo Test","bo@example.com","3 Sample Road","4 Sample Road"),("Cy Test","cy@example.com","5 Sample Road","6 Sample Road")),["Name:Ada Test","Name:Bo Test","Name:Cy Test"]),
"sauce":("https://www.saucedemo.com/","Log in with the values below.",R(LOGIN,("standard_user","secret_sauce"),("locked_out_user","secret_sauce"),("visual_user","secret_sauce")),["Products","locked out","Products"]),
"practice":("https://practicetestautomation.com/practice-test-login/","Log in with the values below.",R(LOGIN,("student","Password123"),("student","wrong pass"),("student","Password123")),["Congratulations","password is invalid","Congratulations"]),
"formy":("https://formy-project.herokuapp.com/form","Fill in the form with the values below and submit it.",R(("first name","last name","job title"),("Ada","Test","Baker"),("Bo","Sample","Miller"),("Cy","Trial","Potter")),["successfully submitted"]*3),
"httpbin":("https://httpbin.org/forms/post","Fill in the order form with the values below and send it.",R(("customer name","telephone","e-mail","delivery instructions"),("Ada Test","555 0101","ada@example.com","ring twice"),("Bo Test","555 0102","bo@example.com","back door"),("Cy Test","555 0103","cy@example.com","call first")),['"custname": "Ada Test"','"custname": "Bo Test"','"custname": "Cy Test"'])}
def go(n):
    url,goal,V,want=PAGES[n]; book=Book(Path(tempfile.mkdtemp(prefix="hand-"))/"b.json"); out=[]
    for i,(v,w) in enumerate(zip(V,want),1):
        h=None; r={"page":n,"n":i}
        try: h=Hand(url,book); h.L.rest(None,8); x=h.do({"goal":goal,"values":v,"skill":n,"expect":[w],"allow":["Submit","Submit order"]},90); r.update({k:x.get(k) for k in("state","by","entered","expect","learned","calls","tokens","secs","why","steps")}); r["ok"]=x["state"]=="done" and all(x["entered"].values()) and all(x["expect"].values())
        except Exception as e: r["error"]=repr(e)[:300]
        finally: h and h.close()
        out.append(r)
    return out
if __name__=="__main__":
    with ThreadPoolExecutor(4) as ex: A=[r for o in ex.map(go,sys.argv[2:] or PAGES) for r in o]
    open(sys.argv[1],"w").writelines(json.dumps(r)+"\n" for r in A)
    for r in A: print(r["page"],r["n"],"ok" if r.get("ok") else "NOT RIGHT",*(r.get(k) for k in("state","by","calls","tokens","secs","learned")),"" if r.get("ok") else (r.get("entered"),r.get("expect"),r.get("why"),r.get("error")))
    for name,P in (("used while fixing",list(PAGES)[:4]),("not used",list(PAGES)[4:])): X=[r for r in A if r["page"] in P]; print(name,sum(bool(r.get("ok")) for r in X),"of",len(X))
