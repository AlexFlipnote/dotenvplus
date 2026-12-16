import os
import tempfile
import unittest

from dotenvplus import DotEnv, ParsingError


class TestDotEnv(unittest.TestCase):
    def setUp(self):
        os.environ["SYSTEM_VAR"] = "system_value"

        self.env_content = (
            "# Comment line\n"
            "STRING_KEY=HelloWorld\n"
            "INT_KEY=1234\n"
            "STR_INT_KEY='1234'\n"
            "FLOAT_KEY=12.34\n"
            "BOOL_TRUE_KEY=true\n"
            "BOOL_FALSE_KEY=false\n"
            "COMMENT_KEY=comment # Comment here\n"
            "NULL_KEY=null\n"
            "NONE_KEY=none\n"
            "NIL_KEY=nil\n"
            "STRING_QUOTED_KEY='quoted_value'\n"
            "HASH_PASS=\"my#super#secret\"\n"
            "INTERPOLATED_KEY=${STRING_KEY}_appended\n"
            "SYS_INTERPOLATED_KEY=${SYSTEM_VAR}\n"
            "export EXPORTED_KEY=exported_value\n"
        )

        self.file_path = ".env"
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write(self.env_content)

    def tearDown(self):
        if os.path.exists(self.file_path):
            os.remove(self.file_path)

        if "SYSTEM_VAR" in os.environ:
            del os.environ["SYSTEM_VAR"]

    def test_parsing_exact_values(self):
        dotenv = DotEnv(self.file_path)

        self.assertEqual(dotenv["STRING_KEY"], "HelloWorld")
        self.assertEqual(dotenv["INT_KEY"], 1234)
        self.assertEqual(dotenv["STR_INT_KEY"], "1234")
        self.assertEqual(dotenv["FLOAT_KEY"], 12.34)
        self.assertTrue(dotenv["BOOL_TRUE_KEY"])
        self.assertFalse(dotenv["BOOL_FALSE_KEY"])
        self.assertIsNone(dotenv["NULL_KEY"])
        self.assertIsNone(dotenv["NONE_KEY"])
        self.assertIsNone(dotenv["NIL_KEY"])
        self.assertEqual(dotenv["STRING_QUOTED_KEY"], "quoted_value")

    def test_edge_cases_and_interpolation(self):
        dotenv = DotEnv(self.file_path)

        self.assertEqual(dotenv["COMMENT_KEY"], "comment")
        self.assertEqual(dotenv["HASH_PASS"], "my#super#secret")
        self.assertEqual(dotenv["INTERPOLATED_KEY"], "HelloWorld_appended")
        self.assertEqual(dotenv["SYS_INTERPOLATED_KEY"], "system_value")
        self.assertEqual(dotenv["EXPORTED_KEY"], "exported_value")

    def test_mismatched_quotes_not_treated_as_string(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("MISMATCHED='value\"\n")

        dotenv = DotEnv(self.file_path)
        # Mismatched quotes should NOT strip quotes or force string type
        self.assertIn("'", dotenv["MISMATCHED"])

    def test_update_system_env(self):
        DotEnv(self.file_path, update_system_env=True)
        self.assertEqual(os.environ.get("STRING_KEY"), "HelloWorld")
        self.assertEqual(os.environ.get("INT_KEY"), "1234")

        del os.environ["STRING_KEY"]
        del os.environ["INT_KEY"]

    def test_mapping_behaviors(self):
        dotenv = DotEnv(self.file_path)
        self.assertIn("STRING_KEY", dotenv)
        self.assertEqual(len(dotenv), 15)

        dotenv["NEW_KEY"] = 99
        self.assertEqual(dotenv["NEW_KEY"], 99)
        del dotenv["NEW_KEY"]
        self.assertNotIn("NEW_KEY", dotenv)

    def test_raises_error_on_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            DotEnv("missing_file.env")

    def test_raises_error_on_key_not_found(self):
        with self.assertRaises(KeyError):
            _ = DotEnv(self.file_path)["NON_EXISTENT_KEY"]

    def test_config_handle_key_not_found(self):
        dotenv_with_handling = DotEnv(self.file_path, handle_key_not_found=True)
        self.assertIsNone(dotenv_with_handling["NON_EXISTENT_KEY"])

    def test_invalid_format(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("INVALID_LINE\n")

        with self.assertRaises(ParsingError):
            DotEnv(self.file_path)

    def test_to_dict_returns_copy(self):
        dotenv = DotEnv(self.file_path)
        d = dotenv.to_dict()
        d["INJECTED"] = "bad"
        self.assertNotIn("INJECTED", dotenv)

    def test_empty_interpolation_not_consumed(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("KEY=${}\n")
        dotenv = DotEnv(self.file_path)
        self.assertEqual(dotenv["KEY"], "${}")

    def test_pathlib_path_accepted(self):
        import pathlib
        dotenv = DotEnv(pathlib.Path(self.file_path))
        self.assertEqual(dotenv["STRING_KEY"], "HelloWorld")

    def test_repr_does_not_expose_values(self):
        dotenv = DotEnv(self.file_path)
        r = repr(dotenv)
        self.assertNotIn("HelloWorld", r)
        self.assertIn("STRING_KEY", r)

    def test_setitem_rejects_invalid_type(self):
        dotenv = DotEnv(self.file_path)
        with self.assertRaises(TypeError):
            dotenv["BAD"] = [1, 2, 3]

    def test_multiline_double_quote(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write('KEY="line one\nline two"\n')
        dotenv = DotEnv(self.file_path)
        self.assertEqual(dotenv["KEY"], "line one\nline two")

    def test_multiline_single_quote(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("KEY='first\nsecond\nthird'\n")
        dotenv = DotEnv(self.file_path)
        self.assertEqual(dotenv["KEY"], "first\nsecond\nthird")

    def test_bare_variable_expansion(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("BASE=hello\nDERIVED=$BASE_world\n")
        dotenv = DotEnv(self.file_path)
        # $BASE_world matches key BASE_world (underscore is part of identifier),
        # which doesn't exist, so the reference is left untouched
        self.assertEqual(dotenv["DERIVED"], "$BASE_world")

    def test_bare_variable_expansion_simple(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write("BASE=hello\nDERIVED=$BASE\n")
        dotenv = DotEnv(self.file_path)
        self.assertEqual(dotenv["DERIVED"], "hello")

    def test_override_false_does_not_overwrite(self):
        os.environ["STRING_KEY"] = "already_set"
        DotEnv(self.file_path, update_system_env=True, override=False)
        self.assertEqual(os.environ["STRING_KEY"], "already_set")
        del os.environ["STRING_KEY"]

    def test_override_true_overwrites(self):
        os.environ["STRING_KEY"] = "already_set"
        DotEnv(self.file_path, update_system_env=True, override=True)
        self.assertEqual(os.environ["STRING_KEY"], "HelloWorld")
        del os.environ["STRING_KEY"]

    def test_encoding_parameter(self):
        with open(self.file_path, "w", encoding="latin-1") as f:
            f.write("KEY=caf\xe9\n")
        dotenv = DotEnv(self.file_path, encoding="latin-1")
        self.assertEqual(dotenv["KEY"], "café")


class TestParserEdgeCases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file_path = os.path.join(self.tmp.name, ".env")
        self.added_env: list[str] = []

    def tearDown(self):
        for key in self.added_env:
            os.environ.pop(key, None)
        self.tmp.cleanup()

    def load(self, content: str, **kwargs) -> DotEnv:
        with open(self.file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return DotEnv(self.file_path, **kwargs)

    # Quotes and comments
    def test_quoted_value_with_trailing_comment(self):
        env = self.load('A="hello" # comment\nB=world\nC=\'x\'   # another\n')
        self.assertEqual(env["A"], "hello")
        self.assertEqual(env["B"], "world")
        self.assertEqual(env["C"], "x")
        self.assertEqual(len(env), 3)

    def test_unterminated_quote_raises(self):
        with self.assertRaises(ParsingError) as ctx:
            self.load('A=ok\nB="never closed\nC=lost\n')
        self.assertIn("line 2", str(ctx.exception))

    def test_characters_after_closing_quote_raise(self):
        with self.assertRaises(ParsingError):
            self.load('A="hello"world\n')

    def test_whitespace_around_equals_with_quotes(self):
        env = self.load('A = "spaced"\n')
        self.assertEqual(env["A"], "spaced")

    def test_multiline_keeps_trailing_whitespace_and_comment_after(self):
        env = self.load('A="first   \nsecond" # comment\nB=1\n')
        self.assertEqual(env["A"], "first   \nsecond")
        self.assertEqual(env["B"], 1)

    def test_hash_in_unquoted_value(self):
        env = self.load(
            "URL=http://x.com/#frag\n"
            "PW=abc#123\n"
            "COLOR=#fff\n"
            "EMPTY= # only a comment\n"
            "TRAIL=value\t# tab comment\n"
        )
        self.assertEqual(env["URL"], "http://x.com/#frag")
        self.assertEqual(env["PW"], "abc#123")
        self.assertEqual(env["COLOR"], "#fff")
        self.assertEqual(env["EMPTY"], "")
        self.assertEqual(env["TRAIL"], "value")

    # Escapes
    def test_double_quote_escapes(self):
        env = self.load(r'A="line1\nline2\tx \"q\" back\\slash \d"' + "\n")
        self.assertEqual(env["A"], 'line1\nline2\tx "q" back\\slash \\d')

    def test_single_quotes_are_literal(self):
        env = self.load("A='raw\\n $HOME ${HOME}'\n")
        self.assertEqual(env["A"], "raw\\n $HOME ${HOME}")

    def test_escaped_quote_inside_multiline(self):
        env = self.load('A="say \\"hi\\"\nbye"\nB=2\n')
        self.assertEqual(env["A"], 'say "hi"\nbye')
        self.assertEqual(env["B"], 2)

    # Interpolation
    def test_undefined_variable_left_untouched(self):
        env = self.load("PW=pa$word\nB=${NOPE_NOT_SET}/x\n")
        self.assertEqual(env["PW"], "pa$word")
        self.assertEqual(env["B"], "${NOPE_NOT_SET}/x")

    def test_escaped_dollar(self):
        env = self.load('NAME=bob\nA=\\$NAME\nB="\\${NAME} $NAME"\n')
        self.assertEqual(env["A"], "$NAME")
        self.assertEqual(env["B"], "${NAME} bob")

    def test_interpolation_uses_raw_text(self):
        env = self.load("N=null\nT=true\nZ=007\nM=${N}_x\nU=${T}\nW=id_${Z}\n")
        self.assertIsNone(env["N"])
        self.assertEqual(env["M"], "null_x")
        self.assertIs(env["U"], True)
        self.assertEqual(env["W"], "id_007")

    def test_quoted_reference_is_not_expanded_twice(self):
        env = self.load("A='$HOME'\nB=${A}\n")
        self.assertEqual(env["B"], "$HOME")

    def test_default_values(self):
        env = self.load(
            "EMPTY=\n"
            "SET=value\n"
            "A=${NOPE_NOT_SET:-fallback}\n"
            "B=${NOPE_NOT_SET-fallback}\n"
            "C=${EMPTY:-fallback}\n"
            "D=${EMPTY-fallback}\n"
            "E=${SET:-fallback}\n"
            "F=${NOPE_NOT_SET:-}\n"
            "PORT=${NOPE_NOT_SET:-5432}\n"
            "G='${NOPE_NOT_SET:-literal}'\n"
            'H="${NOPE_NOT_SET:-with spaces} ok"\n'
        )
        self.assertEqual(env["A"], "fallback")
        self.assertEqual(env["B"], "fallback")
        self.assertEqual(env["C"], "fallback")
        self.assertEqual(env["D"], "")
        self.assertEqual(env["E"], "value")
        self.assertEqual(env["F"], "")
        self.assertEqual(env["PORT"], 5432)
        self.assertEqual(env["G"], "${NOPE_NOT_SET:-literal}")
        self.assertEqual(env["H"], "with spaces ok")

    def test_nested_default_values(self):
        env = self.load(
            "HOST=db\n"
            "A=${NOPE_NOT_SET:-$HOST}\n"
            "B=${NOPE_NOT_SET:-${HOST}:5432}\n"
            "C=${NOPE_NOT_SET:-${ALSO_NOT_SET:-deep}}\n"
            "D=${NOPE_NOT_SET:-${ALSO_NOT_SET}}\n"
        )
        self.assertEqual(env["A"], "db")
        self.assertEqual(env["B"], "db:5432")
        self.assertEqual(env["C"], "deep")
        self.assertEqual(env["D"], "${ALSO_NOT_SET}")

    def test_default_uses_system_env(self):
        os.environ["DEP_SYS_HOST"] = "from_system"
        self.added_env.append("DEP_SYS_HOST")
        env = self.load("A=${DEP_SYS_HOST:-fallback}\n")
        self.assertEqual(env["A"], "from_system")

    # Keys
    def test_keys_with_dots_and_dashes(self):
        env = self.load(
            "app.port=8080\n"
            "my-key=dashed\n"
            "A=${app.port}\n"
            "B=${my-key}\n"
            "C=$HOST_NOT_SET-dev\n"
            "D=${NOPE_NOT_SET-key}\n"
            "E=${my-key:-unused}\n"
        )
        self.assertEqual(env["app.port"], 8080)
        self.assertEqual(env["my-key"], "dashed")
        self.assertEqual(env["A"], 8080)
        self.assertEqual(env["B"], "dashed")
        self.assertEqual(env["C"], "$HOST_NOT_SET-dev")
        self.assertEqual(env["D"], "key")
        self.assertEqual(env["E"], "dashed")

    def test_bom_is_stripped(self):
        with open(self.file_path, "wb") as f:
            f.write("FIRST=1\nSECOND=2\n".encode("utf-8-sig"))
        env = DotEnv(self.file_path)
        self.assertEqual(env["FIRST"], 1)
        self.assertEqual(env["SECOND"], 2)

    # Type conversion
    def test_leading_zeros_stay_strings(self):
        env = self.load("ZIP=01234\nMODE=0755\nZERO=0\nNEG=-12\nF=0.5\nBADF=00.5\n")
        self.assertEqual(env["ZIP"], "01234")
        self.assertEqual(env["MODE"], "0755")
        self.assertEqual(env["ZERO"], 0)
        self.assertEqual(env["NEG"], -12)
        self.assertEqual(env["F"], 0.5)
        self.assertEqual(env["BADF"], "00.5")

    def test_update_system_env_uses_raw_text(self):
        self.added_env += ["DEP_NULL", "DEP_BOOL", "DEP_ZIP"]
        self.load("DEP_NULL=null\nDEP_BOOL=true\nDEP_ZIP=01234\n", update_system_env=True)
        self.assertEqual(os.environ["DEP_NULL"], "null")
        self.assertEqual(os.environ["DEP_BOOL"], "true")
        self.assertEqual(os.environ["DEP_ZIP"], "01234")

    # Mapping contract
    def test_handle_key_not_found_mapping_contract(self):
        env = self.load("A=1\n", handle_key_not_found=True)
        self.assertIsNone(env["MISSING"])
        self.assertNotIn("MISSING", env)
        self.assertIn("A", env)
        self.assertEqual(env.get("MISSING", "default"), "default")
        self.assertEqual(env.pop("MISSING", "default"), "default")
        with self.assertRaises(KeyError):
            env.pop("MISSING")
        self.assertEqual(env.setdefault("NEW", "x"), "x")
        self.assertEqual(env["NEW"], "x")

    def test_as_typed_returns_copy(self):
        env = self.load("A=1\n")
        typed = env.as_typed()
        typed["INJECTED"] = [1, 2]
        self.assertNotIn("INJECTED", env)


if __name__ == "__main__":
    unittest.main()
