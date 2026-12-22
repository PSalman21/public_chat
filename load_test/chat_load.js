import ws from 'k6/ws';
import { check } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const USERS = Number(__ENV.USERS) || 100;

const msgSent = new Counter('msg_sent');
const msgEchoed = new Counter('msg_echoed');
const msgLatency = new Trend('msg_latency');
const wsErrors = new Counter('ws_errors');

export const options = {
  scenarios: {
    chat: {
      executor: 'constant-vus',
      vus: USERS,
      duration: '2m',
    },
  },
  thresholds: {
    msg_sent: [`count > ${USERS * 100}`],
    msg_echoed: [`count > ${USERS * 100}`],
    msg_latency: ['p(95) < 500'],
    ws_errors: ['count == 0'],
  },
};

export default function () {
  const username = `user_${__VU}`;
  const url = `ws://localhost:8000/ws/${username}`;
  const sentAt = {};
  const startedAt = Date.now();
  let sequence = 0;

  const res = ws.connect(url, {}, function (socket) {
    let intervalId = null;

    socket.on('open', () => {
      intervalId = socket.setInterval(() => {
        sequence += 1;
        const text = `loadtest-${__VU}-${sequence}-${Date.now()}`;
        sentAt[text] = Date.now();
        socket.send(JSON.stringify({ text }));
        msgSent.add(1);
      }, 1000);
    });

    socket.on('message', (data) => {
      let msg;
      try {
        msg = JSON.parse(data);
      } catch {
        return;
      }
      if (
        msg.type === 'message' &&
        msg.username === username &&
        sentAt[msg.text] !== undefined
      ) {
        msgLatency.add(Date.now() - sentAt[msg.text]);
        delete sentAt[msg.text];
        msgEchoed.add(1);
      }
    });

    socket.on('error', () => {
      wsErrors.add(1);
    });

    socket.on('close', () => {
      if (intervalId !== null) {
        socket.clearInterval(intervalId);
      }
      if (Date.now() - startedAt < 110000) {
        wsErrors.add(1);
      }
    });

    socket.setTimeout(() => socket.close(), 118000);
  });

  check(res, {
    'Connected successfully': (r) => r && r.status === 101,
  });
}