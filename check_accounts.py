from priority_finder import app
from app import roles, sponsors
import tempfile
with tempfile.TemporaryDirectory() as folder:
    app.config.update(TESTING=True,DATABASE=folder+'/test.sqlite')
    c=app.test_client()
    home=c.get("/")
    assert b"Guest" in home.data and "Set-Cookie" not in home.headers and b"password" not in home.data
    def post(path,**data):
        c.get(path)
        with c.session_transaction() as s:
            data['token']=s['token']
        return c.post(path,data=data,follow_redirects=True).data
    a=dict(email='a@example.org', password='sample-pass-1234')
    assert b'Save profile' in post('/register',**a)
    p=dict(name='Test Person',location='London',sponsor=sponsors[0])
    assert b'Check your' in post('/profile',role=roles[:2],**p)
    assert b'Profile saved' in post('/profile',role=roles[0],**p)
    post('/logout')
    assert c.get('/profile').status_code==302
    assert b'Test Person' not in post('/register',email='b@example.org',password=a['password'])
    post('/logout')
    assert b'Test Person' in post('/login',**a)
    assert b'Profile saved' in post('/profile',role=roles[1],**p)
    assert c.post('/profile').status_code==400
    print('Passed')
