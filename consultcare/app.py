# app.py - ConsultCare entry point
#
# Run:   python app.py
# Other: flask --app app db upgrade      (create/update MySQL tables)
#        flask --app app seed-demo       (add demo doctors and a demo patient)

import os

from backend import create_app
from backend.extensions import socketio

app = create_app()


if __name__ == '__main__':
    debug = os.getenv('FLASK_DEBUG', '0').strip().lower() in ('1', 'true', 'yes')
    host = os.getenv('FLASK_HOST', '127.0.0.1')   # 127.0.0.1 = only this computer can connect
    port = int(os.getenv('FLASK_PORT', '5000'))
    print(f'\nOpen http://{host}:{port}\n')
    socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
