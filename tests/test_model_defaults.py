"""The fast default follows the template; explicit user overrides are preserved until reset."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from jira_agent import CFG
from jira_agent.runtime import DEFAULT_SETTINGS
from jira_agent.state import logout, user_state
from jira_agent.web import install


def test_effective_model_and_empty_override_follow_template_default():
    owner = 'model-defaults@example.test'
    logout(owner)
    user_state(owner).settings = dict(DEFAULT_SETTINGS)
    user_state(owner).skills = {}
    app = FastAPI(); install(app)
    try:
        with TestClient(app, headers={'x-forwarded-email': owner}) as client:
            status = client.get('/jira/api/me').json()
            assert CFG['llm']['deployment'] == status['effective_deployment'] == 'gpt-4.1-mini'
            assert status['defaults']['detailed_deployment'] == 'gpt-4.1'
            client.post('/jira/api/settings', json={'azure_deployment': 'gpt-4o-2'})
            assert client.get('/jira/api/me').json()['effective_deployment'] == 'gpt-4o-2'
            client.post('/jira/api/settings', json={'azure_deployment': ''})
            status = client.get('/jira/api/me').json()
            assert status['effective_deployment'] == 'gpt-4.1-mini'
            assert status['settings']['azure_deployment'] == ''
    finally:
        logout(owner)


def test_chat_model_picker_only_accepts_team_models_and_keeps_other_settings():
    owner = 'model-picker@example.test'
    logout(owner)
    user_state(owner).settings = {**DEFAULT_SETTINGS, 'rules': 'Kurz antworten'}
    user_state(owner).skills = {}
    app = FastAPI(); install(app)
    try:
        with TestClient(app, headers={'x-forwarded-email': owner}) as client:
            assert 'gpt-5.2' in client.get('/jira/api/me').json()['model_choices']
            assert client.post('/jira/api/model', json={'deployment': 'gpt-5.2'}).json()['effective_deployment'] == 'gpt-5.2'
            status = client.get('/jira/api/me').json()
            assert status['effective_deployment'] == 'gpt-5.2' and status['settings']['rules'] == 'Kurz antworten'
            assert client.post('/jira/api/model', json={'deployment': 'evil-model'}).status_code == 400
            client.post('/jira/api/model', json={'deployment': CFG['llm']['deployment']})
            assert client.get('/jira/api/me').json()['settings']['azure_deployment'] == ''
            client.post('/jira/api/settings', json={'llm_provider': 'azure_own'})
            assert client.post('/jira/api/model', json={'deployment': 'gpt-4.1'}).status_code == 400
    finally:
        logout(owner)
