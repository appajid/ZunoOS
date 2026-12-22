#!/usr/bin/env python3
"""A stand-in for greetd's socket, for testing zuno-greeter without logging in.
   fake-greetd.py SOCKET LOG   — accepts user 'anu' with password 'correct horse'."""
import json, os, socket, struct, sys

path, log = sys.argv[1], sys.argv[2]
if os.path.exists(path): os.unlink(path)
srv = socket.socket(socket.AF_UNIX); srv.bind(path); srv.listen(1)
def say(c, o): b = json.dumps(o).encode(); c.sendall(struct.pack('=I', len(b)) + b)
with open(log, 'a') as out:
    while True:
        c, _ = srv.accept(); user = None; authed = False
        while True:
            h = c.recv(4)
            if len(h) < 4: break
            n = struct.unpack('=I', h)[0]; req = json.loads(c.recv(n))
            out.write(json.dumps({k: ('***' if k == 'response' else v) for k, v in req.items()}) + '\n'); out.flush()
            t = req['type']
            if t == 'create_session':
                user = req['username']; say(c, {'type': 'auth_message', 'auth_message_type': 'secret', 'auth_message': 'Password: '})
            elif t == 'post_auth_message_response':
                ok = user == 'anu' and req.get('response') == 'correct horse'; authed = ok
                say(c, {'type': 'success'} if ok else {'type': 'error', 'error_type': 'auth_error', 'description': 'bad'})
            elif t == 'start_session':
                # Like greetd: only an authenticated session may start.
                if authed: say(c, {'type': 'success'}); out.write('SESSION_STARTED\n'); out.flush()
                else: say(c, {'type': 'error', 'error_type': 'error', 'description': 'not authenticated'}); out.write('REFUSED_UNAUTHENTICATED_START\n'); out.flush()
            elif t == 'cancel_session':
                user = None; authed = False; say(c, {'type': 'success'})
        c.close()
