import unittest
import util  # noqa: F401
from util import run_steps
from ceibo.core.jobs import parse_progress, explain
from ceibo.core.steps import Step, group, sh


class Jobs(unittest.TestCase):
    def test_ok_and_two_line_tail(self):
        r = run_steps([sh("a", "echo uno; echo dos; echo tres; sleep 0.4")])
        self.assertEqual(r["state"], "done")
        self.assertIn("tres", r["text"])

    def test_error_stops(self):
        r = run_steps([sh("a", "exit 3"), sh("b", "echo NUNCA-LLEGA")])
        self.assertEqual(r["state"], "error")
        self.assertIn("código 3", r["error"])
        self.assertNotIn("$ bash -c 'echo NUNCA", r["text"])

    def test_optional_continues(self):
        self.assertEqual(run_steps([sh("a", "exit 3", optional=True), sh("b", "true")])["state"], "done")

    def test_detects_question(self):
        r = run_steps([sh("a", 'read -p "¿Continuar? [y/N] " x; echo "eligió:$x"')], ["y"])
        self.assertEqual((r["state"], r["asked"]), ("done", 1))
        self.assertIn("eligió:y", r["text"])

    def test_detects_question_without_prompt(self):
        r = run_steps([sh("a", 'echo Elige un numero; read x; echo "fue:$x"')], ["7"])
        self.assertIn("fue:7", r["text"])

    def test_password_is_hidden(self):
        r = run_steps([sh("a", 'read -s -p "Password: " x; echo; echo "largo:${#x}"')], ["secreta"])
        self.assertTrue(r["password"])
        self.assertIn("largo:7", r["text"])
        self.assertNotIn("secreta", r["text"])

    def test_quiet_command_is_not_a_question(self):
        self.assertEqual(run_steps([sh("a", "echo Compilando; sleep 2.5")])["asked"], 0)

    def test_has_real_terminal(self):
        self.assertIn("es-tty", run_steps([sh("a", "[ -t 0 ] && [ -t 1 ] && : </dev/tty && echo es-tty")])["text"])

    def test_missing_program(self):
        self.assertEqual(run_steps([Step("a", ["no-existe-ceibo"])])["state"], "error")

    def test_python_step_error(self):
        def fail(log):
            raise ValueError("algo salió mal")
        self.assertEqual(run_steps([Step("a", func=fail)])["error"], "algo salió mal")

    def test_progress_formats(self):
        self.assertAlmostEqual(parse_progress("(3/10) installing foo [####----] 50%"), 0.25)
        self.assertAlmostEqual(parse_progress("Progress: [ 45%] [####....]"), 0.45)
        self.assertAlmostEqual(parse_progress("[ 12/24] Linking"), 11.5 / 24)
        self.assertEqual(parse_progress("sin datos"), -1.0)

    def test_root_steps_ask_once(self):
        merged = group([Step("a", ["x", "a b"], root=True), Step("b", ["y"], root=True), Step("c", ["z"])])
        self.assertEqual(len(merged), 2)
        self.assertIn("x 'a b'\ny", merged[0].argv[-1])

    def test_hints(self):
        self.assertIn("Otro gestor", explain("error: unable to lock database", 1))


if __name__ == "__main__":
    unittest.main()
