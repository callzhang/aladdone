"""Lends the hand to a conversation: a connector (MCP, over stdin/stdout) for Claude Code or any other program that speaks it. LLM_API_KEY must be set.
{"mcpServers":{"hand":{"command":"python","args":["…/hand/server.py"],"env":{"LLM_API_KEY":"${LLM_API_KEY}"}}}}"""
import atexit, json, sys, time
from typing import Any
from urllib.parse import urlparse
import anyio
from mcp.server.fastmcp import FastMCP
from hand import Hand, Book
H=[None]; B=Book()
M=FastMCP("hand",instructions="A fast hand for web pages: it opens a page in its own private browser (no logins, nothing of the user's session), carries out one job and reports what it really saw. You keep the conversation, the background and the judgement; hand it only what this job needs. It gets faster with every repeat of the same kind of job.")
def close():
    if H[0]: h,H[0]=H[0],None; h.close()
atexit.register(close)
@M.tool()
async def hand_do(goal:str,values:dict[str,Any]={},url:str|None=None,skill:str|None=None,background:str="",limits:str="",expect:list[str]=[],allow:list[str]=[])->str:
    """Carry out one job on a web page, e.g. fill in and save a form, or go through the steps of a test.

    goal: what to do, in one or two sentences, without the data. values: every piece of data to enter or choose, by name, exactly as it should appear (dates in the format of the page, yes/no for checkboxes). Rows of a table in the form: a list, e.g. {"parts":[{"name":"lamp","number":"2"},{"name":"desk","number":"1"}]}.
    url: the page to start from; leave it out to continue on the page that is open. skill: a short stable name for this kind of job (look at hand_skills first and use the same name and the same value names again).
    background: only what the hand needs to know to do this. limits: what it must not do. expect: texts that must be on the page at the end if the page works correctly; work them out yourself beforehand. They are compared by the program and not shown to the hand.
    allow: names of buttons that cannot be undone (delete, send, submit, pay ...) and that THE USER has agreed to. Never fill this in without the user's OK; without it the hand stops there and says so.

    The answer: state (done, stuck, no reaction, needs your OK, stopped); entered: for each value whether it was really in the form; fields: in which field it is, check this the first times, a value in the wrong field is learned too; expect: for each text whether it is on the page; screen: the words on the page.
    Reading it as a test result: entered all true and an expected text missing, or "no reaction": a fault of the page. entered false somewhere: the hand's mistake, not a fault of the page; run it again."""
    if url and urlparse(url).scheme not in("http","https"): return "Only http and https addresses."
    def work():
        if not H[0]:
            if not url: return {"error":"No page is open yet; give a url."}
            H[0]=Hand(url,B)
        elif url: H[0].go(url)
        return H[0].do({"goal":goal,"values":values,"skill":skill,"background":background,"limits":limits,"expect":expect,"allow":allow})
    return json.dumps(await anyio.to_thread.run_sync(work),ensure_ascii=False)
@M.tool()
def hand_skills()->str:
    """The kinds of jobs the hand has done before, with the names of their values. ready: the program does it by itself, without a model. trial: done once, still being checked."""
    return json.dumps([{"skill":k,"values":w["values"],"state":w["state"]} for k,W in B.all.items() for w in W if w["state"]!="old"],ensure_ascii=False)
@M.tool()
def hand_confirm(skill:str,good:bool)->str:
    """Tell the hand whether the user found its last job of this kind right. Right: it may do it by itself from now on. Wrong: it forgets how it did it."""
    return B.confirm(skill,good)
@M.tool()
def hand_stop()->str:
    """Stop the job that is running."""
    if H[0]: H[0].stop()
    return "stopping"
@M.tool()
async def hand_close()->str:
    """Close the browser of the hand."""
    await anyio.to_thread.run_sync(close); return "closed"
if __name__=="__main__": M.run()
