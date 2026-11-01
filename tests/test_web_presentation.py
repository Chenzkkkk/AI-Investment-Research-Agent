"""The new presentation must delegate to the existing task store and preserve evidence."""
import json
from types import SimpleNamespace
from unittest.mock import patch
from fastapi.testclient import TestClient
import pytest
from investment_agent.config import Settings
from investment_agent.research_runtime import ResearchStore
from web import server


@pytest.fixture
def web(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'ROOT',tmp_path)
    settings=Settings(root=tmp_path,deepseek_key='private-test-key',mcp_key='private-mcp-key')
    monkeypatch.setattr(server.Settings,'load',lambda:settings)
    started=[]
    worker=SimpleNamespace(store=ResearchStore(tmp_path),start=lambda tid,cfg:started.append((tid,cfg)))
    monkeypatch.setattr(server,'runner',lambda:worker)
    return TestClient(server.app),worker,started,tmp_path


def test_bootstrap_counts_and_no_credentials(web):
    client,worker,started,root=web
    directory=root/'data/reports';directory.mkdir(parents=True)
    for ident,kind in [('a'*32,'ashare'),('b'*32,'intelligence')]:
        (directory/(ident+'.json')).write_text(json.dumps({'question':'研究问题','report':'## 主要判断\n\n待核验。','research_type':kind}),encoding='utf-8')
    response=client.get('/api/bootstrap');assert response.status_code==200
    assert response.json()['counts']=={'total':2,'ashare':1,'intelligence':1}
    assert 'private-test-key' not in response.text and 'private-mcp-key' not in response.text
    assert not started


def test_research_uses_original_task_and_conversation_contract(web):
    client,worker,started,root=web
    payload={'question':'请核验现金流','mode':'ashare','style':'value','reasoning_effort':'max',
             'constraints':{'horizon':'1—3 年','risk':'较低'},'sources':{'public':True,'choice':False,'miaoxiang':False}}
    response=client.post('/api/research',json=payload);assert response.status_code==200
    task=worker.store.task(response.json()['id'])
    assert task['question']==payload['question'] and task['status']=='queued'
    assert json.loads(task['profile'])['reasoning_effort']=='max'
    assert json.loads(task['profile'])['constraints']['horizon']=='1—3 年'
    assert started[0][0]==task['id'] and started[0][1].reasoning_effort=='max'
    assert not started[0][1].enable_choice
    assert len(worker.store.messages(task['conversation_id']))==1
    # A duplicate while the same conversation is active returns the existing task.
    again=client.post('/api/research',json={**payload,'conversation_id':task['conversation_id']})
    assert again.json()['id']==task['id']


def test_cancel_resume_and_invalid_requests(web):
    client,worker,started,root=web
    assert client.post('/api/research',json={'question':'   '}).status_code==422
    assert client.post('/api/research',json={'question':'问题','mode':'invalid'}).status_code==422
    assert not started
    result=client.post('/api/research',json={'question':'有效的问题'}).json()
    tid=result['id']
    assert client.post('/api/task/'+tid+'/cancel').status_code==200
    assert worker.store.task(tid)['status']=='cancelled'
    assert client.post('/api/task/'+tid+'/resume').status_code==200
    assert worker.store.task(tid)['status']=='queued'
    assert client.get('/api/task/not-a-task').status_code==404
    assert client.get('/api/report/report/not-a-file').status_code==404
    assert client.post('/api/research',json={'question':'跨站调用'},headers={'Origin':'https://unrelated.example'}).status_code==403


def test_report_reader_preserves_saved_content(web):
    client,worker,started,root=web
    directory=root/'data/reports';directory.mkdir(parents=True)
    ident='d'*32
    (directory/(ident+'.json')).write_text(json.dumps({'question':'样本研究','report':'# 样本研究\n\n原始结论，保留缺口。','status':'partial','trace':[]}),encoding='utf-8')
    response=client.get('/api/report/report/'+ident)
    assert response.status_code==200
    assert '原始结论，保留缺口。' in response.json()['report']
    assert response.json()['status']=='partial'
    assert not started
    assert client.post('/api/favorite/report/'+ident).json()['favorite'] is True
    assert 'report:'+ident in client.get('/api/bootstrap').json()['favorites']
    assert client.post('/api/favorite/report/'+ident).json()['favorite'] is False


def test_public_example_is_isolated_and_does_not_start_research(web):
    client,worker,started,root=web
    directory=root/'examples';directory.mkdir()
    example={'question':'公开案例','report':'# 已复核节选','status':'completed','public_charts':{'candles':[],'finances':[],'warnings':[]}}
    (directory/'technology-workflow.json').write_text(json.dumps(example),encoding='utf-8')
    assert client.get('/api/report/example/technology').status_code==200
    assert client.get('/api/report/example/technology/charts').json()==example['public_charts']
    assert client.get('/api/report/example/unknown').status_code==404
    assert client.get('/api/bootstrap').json()['counts']['total']==0
    assert not started
