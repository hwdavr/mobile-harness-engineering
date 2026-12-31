package harness.detekt

import io.gitlab.arturbosch.detekt.api.Config
import io.gitlab.arturbosch.detekt.test.lint
import org.junit.Assert.assertEquals
import org.junit.Test

class HandlerDoesNothingTest {
    private fun messages(body: String, annotation: String = "") =
        HandlerDoesNothing(Config.empty).lint("$annotation fun screen() {\n$body\n}").map { it.message.substringBefore(".") }

    private fun assertAccepted(vararg bodies: String) =
        bodies.forEach { assertEquals(it, emptyList<String>(), messages(it)) }

    private fun assertRejected(problem: String, vararg bodies: String) =
        bodies.forEach { assertEquals(it, listOf(problem), messages(it)) }

    @Test
    fun `rejects handlers that do nothing`() {
        assertRejected(
            "onClick does nothing",
            "Button(onClick = {})",
            "Button(onClick = { Unit })",
            "Button(onClick = { _ -> })",
            "Button(onClick = save@{})",
        )
        assertRejected("action does nothing", "Row(action = {})")
        assertRejected("clickable does nothing", "Modifier.clickable {}", "Modifier.clickable(role = Role.Button) {}")
    }

    @Test
    fun `rejects handlers that only log`() {
        assertRejected(
            "onClick only logs",
            "Button(onClick = { Log.d(TAG, \"clicked\") })",
            "Button(onClick = { android.util.Log.d(TAG, \"clicked\") })",
            "Button(onClick = { Timber.tag(TAG).d(\"clicked\") })",
            "Button(onClick = { println(\"a\"); logger?.info(\"b\") })",
        )
        assertRejected("clickable only logs", "Modifier.clickable { println(\"clicked\") }")
    }

    @Test
    fun `reports every handler of a call`() {
        assertEquals(
            listOf("onSave does nothing", "onClose only logs"),
            messages("Editor(onSave = {}, onOpen = { open() }, onClose = { println() })"),
        )
    }

    @Test
    fun `accepts handlers that act or explain themselves`() {
        assertAccepted(
            "Button(onClick = { save() })",
            "Button(onClick = { Log.d(TAG, \"clicked\"); save() })",
            "Button(onClick = viewModel::save)",
            "Button(onClick = { /* The sheet closes itself. */ })",
            "Button(onClick = {\n// The sheet closes itself.\n})",
        )
    }

    @Test
    fun `accepts controls that are switched off and other empty lambdas`() {
        assertAccepted(
            "Boxes(enabled = false, onTick = {})",
            "Field(readOnly = true, onChange = {})",
            "Modifier.clickable(enabled = false) {}",
            "Modifier.clearAndSetSemantics {}",
            "Modifier.semantics(mergeDescendants = true) {}",
            "fun row(onRetry: () -> Unit = {}) = onRetry()",
        )
    }

    @Test
    fun `accepts previews`() {
        assertEquals(emptyList<String>(), messages("Button(onClick = {})", annotation = "@PhonePreview"))
    }
}
