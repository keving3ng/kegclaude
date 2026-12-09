import { noSwallowedCatch } from "../../eslint/rules/no-swallowed-catch.js";
import { ruleTester } from "./rule-tester.mjs";

const swallowed = [{ messageId: "swallowed" }];

ruleTester.run("keg/no-swallowed-catch", noSwallowedCatch, {
  valid: [
    "try { run(); } catch (error) { throw new Error('run failed', { cause: error }); }",
    "try { run(); } catch (error) { log.error('run failed', error); }",
    "try { run(); } catch ({ message }) { report(message); }",
    "try { run(); } catch { throw new Error('run failed'); }",
    "try { run(); } catch (error) { if (isRetryable(error)) { retry(); } }",
  ],
  invalid: [
    { code: "try { run(); } catch {}", errors: swallowed },
    { code: "try { run(); } catch (error) {}", errors: swallowed },
    { code: "try { run(); } catch { return null; }", languageOptions: { sourceType: "script", parserOptions: { ecmaFeatures: { globalReturn: true } } }, errors: swallowed },
    { code: "try { run(); } catch (error) { console.log('failed'); }", errors: swallowed },
    { code: "try { run(); } catch { later(() => { throw new Error('too late'); }); }", errors: swallowed },
  ],
});
