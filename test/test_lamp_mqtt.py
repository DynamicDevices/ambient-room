# SPDX-License-Identifier: GPL-3.0-or-later
# Assisted-by: Briar
import datetime
import json
from pathlib import Path
import ssl
import sys
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/guest"))
from lamp_mqtt import LampSubscriber
from lamp_state import LampState


class SubscriberTests(unittest.TestCase):
    def setUp(self):
        self.clock = 1800000000.0
        self.client = Mock()
        self.client.subscribe.return_value = (0, 42)
        self.topic = "test/ambient/lamp/state"
        self.state = LampState(now=lambda: self.clock, monotonic=lambda: self.clock)
        self.sub = LampSubscriber(host="broker.example.invalid", username="ambient_test",
                                  password="x" * 32, topic=self.topic,
                                  client=self.client, state=self.state)

    def message(self, state="on", topic=None):
        stamp = datetime.datetime.fromtimestamp(self.clock, datetime.timezone.utc).isoformat()
        return SimpleNamespace(topic=self.topic if topic is None else topic,
                               payload=json.dumps(dict(schema=1, state=state, observed_at=stamp)).encode())

    def connect(self):
        self.client.on_connect(self.client, None, {}, 0)
        self.client.on_subscribe(self.client, None, 42, [1])

    def test_tls_verifies_chain_and_hostname(self):
        context = self.client.tls_set_context.call_args.args[0]
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertGreaterEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.client.tls_insecure_set.assert_not_called()

    def test_scoped_ca_only_without_disabling_name_or_chain_verification(self):
        with tempfile.TemporaryDirectory(prefix='ambient-lamp-ca-test-') as name:
            ca=Path(name)/'ca.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                            '-subj','/CN=Ambient-Test-Only','-keyout',str(Path(name)/'ca.key'),'-out',str(ca)],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            client=Mock()
            LampSubscriber(host='ambient-room-mqtt.internal',username='ambient_test',password='x'*32,
                           topic=self.topic,ca_file=str(ca),client=client)
            context=client.tls_set_context.call_args.args[0]
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
            self.assertEqual(len(context.get_ca_certs()),1,'only the explicitly supplied test CA is trusted')
            client.tls_insecure_set.assert_not_called()
            with self.assertRaises((OSError,ssl.SSLError)):
                LampSubscriber(host='ambient-room-mqtt.internal',username='ambient_test',password='x'*32,
                               topic=self.topic,ca_file=str(Path(name)/'missing.pem'),client=Mock())

    def test_no_state_before_successful_subscription(self):
        self.client.on_connect(self.client, None, {}, 0)
        self.client.on_message(self.client, None, self.message())
        self.assertEqual(self.sub.snapshot(), "unknown")
        self.client.on_subscribe(self.client, None, 42, [128])
        self.client.on_message(self.client, None, self.message())
        self.assertEqual(self.sub.snapshot(), "unknown")

    def test_exact_topic_and_disconnect(self):
        self.connect()
        self.client.subscribe.assert_called_once_with(self.topic, qos=1)
        self.client.on_message(self.client, None, self.message(topic="other/state"))
        self.assertEqual(self.sub.snapshot(), "unknown")
        self.client.on_message(self.client, None, self.message())
        self.assertEqual(self.sub.snapshot(), "on")
        self.client.on_disconnect(self.client, None, 1)
        self.assertEqual(self.sub.snapshot(), "unknown")
        self.connect()
        self.assertEqual(self.sub.snapshot(), "unknown")
        self.clock += 1
        self.client.on_message(self.client, None, self.message("off"))
        self.assertEqual(self.sub.snapshot(), "off")
        self.client.publish.assert_not_called()

    def test_start_stop_and_freshness(self):
        self.sub.start()
        self.client.connect_async.assert_called_once_with("broker.example.invalid", 8883, keepalive=30)
        self.connect()
        self.client.on_message(self.client, None, self.message())
        self.clock += 91
        self.assertEqual(self.sub.snapshot(), "unknown")
        self.sub.close()
        self.client.disconnect.assert_called_once()
        self.client.loop_stop.assert_called_once()

    def test_no_wildcard_or_plain_ip(self):
        for field, value in (("topic", "test/#"), ("topic", "test/+"),
                             ("host", "127.0.0.1"), ("password", "short"),
                             ("ca_file", "relative.pem"), ("ca_file", 7), ("ca_file", "/invalid\x00.pem")):
            args = dict(host="broker.example.invalid", username="ambient_test", password="x" * 32,
                        topic=self.topic, client=Mock())
            args[field] = value
            with self.assertRaises(ValueError):
                LampSubscriber(**args)

    def test_partial_start_failure_releases_client_and_preserves_error(self):
        for phase in ('connect_async', 'loop_start'):
            with self.subTest(phase=phase):
                self.client.reset_mock()
                getattr(self.client, phase).side_effect = RuntimeError('startup failure')
                with self.assertRaisesRegex(RuntimeError, 'startup failure'):
                    self.sub.start()
                self.client.disconnect.assert_called_once()
                self.client.loop_stop.assert_called_once()
                self.assertFalse(self.sub.running)
                self.assertEqual(self.sub.snapshot(), 'unknown')
                self.sub.close()
                self.client.loop_stop.assert_called_once()
                getattr(self.client, phase).side_effect = None

    def test_disconnect_failure_still_stops_loop_and_clears_running(self):
        self.sub.start()
        self.client.disconnect.side_effect = RuntimeError('disconnect failure')
        with self.assertRaisesRegex(RuntimeError, 'disconnect failure'):
            self.sub.close()
        self.client.loop_stop.assert_called_once()
        self.assertFalse(self.sub.running)
        self.sub.close()
        self.client.disconnect.assert_called_once()

    def test_late_callback_during_shutdown_cannot_restore_connected_state(self):
        self.sub.start()
        def late_callback():
            self.connect()
            self.client.on_message(self.client, None, self.message())
        self.client.loop_stop.side_effect = late_callback
        self.sub.close()
        self.assertEqual(self.sub.snapshot(), 'unknown')
        self.assertFalse(self.state.connected)


if __name__ == "__main__":
    unittest.main()
