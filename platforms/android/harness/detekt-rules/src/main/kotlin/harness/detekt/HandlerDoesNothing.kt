package harness.detekt

import io.gitlab.arturbosch.detekt.api.CodeSmell
import io.gitlab.arturbosch.detekt.api.Config
import io.gitlab.arturbosch.detekt.api.Debt
import io.gitlab.arturbosch.detekt.api.Entity
import io.gitlab.arturbosch.detekt.api.Issue
import io.gitlab.arturbosch.detekt.api.Rule
import io.gitlab.arturbosch.detekt.api.Severity
import org.jetbrains.kotlin.com.intellij.psi.PsiComment
import org.jetbrains.kotlin.psi.KtCallExpression
import org.jetbrains.kotlin.psi.KtExpression
import org.jetbrains.kotlin.psi.KtLabeledExpression
import org.jetbrains.kotlin.psi.KtLambdaExpression
import org.jetbrains.kotlin.psi.KtNamedFunction
import org.jetbrains.kotlin.psi.KtQualifiedExpression
import org.jetbrains.kotlin.psi.psiUtil.anyDescendantOfType

/**
 * Rule IMPL: a handler passed to a control does what the requirement asks; it is not empty and does not only log.
 *
 * Defaults (`onRetry: () -> Unit = {}`), previews and controls that are switched off in the same call are accepted.
 * A handler that is empty on purpose says why in a comment inside it.
 */
class HandlerDoesNothing(config: Config) : Rule(config) {
    override val issue = Issue(
        javaClass.simpleName,
        Severity.Defect,
        "A handler that is empty or only logs leaves the control without behavior.",
        Debt.TWENTY_MINS,
    )

    override fun visitNamedFunction(function: KtNamedFunction) {
        val isPreview = function.annotationEntries.any { it.shortName?.asString()?.endsWith("Preview") == true }
        if (!isPreview) super.visitNamedFunction(function)
    }

    override fun visitCallExpression(expression: KtCallExpression) {
        super.visitCallExpression(expression)
        if (expression.isSwitchedOff()) return
        val callee = expression.calleeExpression?.text
        expression.valueArguments.forEach { argument ->
            val name = argument.getArgumentName()?.asName?.asString()
            val handler = when {
                name != null -> name.takeIf(HANDLER_NAME::matches)
                else -> callee.takeIf { it in CLICK_MODIFIERS }
            }
            val lambda = argument.getArgumentExpression()?.unwrapLambda()
            if (handler != null && lambda != null) check(handler, lambda)
        }
    }

    private fun check(handler: String, lambda: KtLambdaExpression) {
        val statements = lambda.bodyExpression?.statements.orEmpty()
        val problem = when {
            lambda.anyDescendantOfType<PsiComment>() -> return
            statements.all { it.text == "Unit" } -> "does nothing"
            statements.all { it.isLogging() } -> "only logs"
            else -> return
        }
        val message = "$handler $problem. Handle it, or say in a comment inside it why nothing is needed."
        report(CodeSmell(issue, Entity.from(lambda), message))
    }

    private fun KtCallExpression.isSwitchedOff() = valueArguments.any {
        "${it.getArgumentName()?.asName}=${it.getArgumentExpression()?.text}" in SWITCHED_OFF
    }

    private fun KtExpression.unwrapLambda(): KtLambdaExpression? =
        this as? KtLambdaExpression ?: (this as? KtLabeledExpression)?.baseExpression?.unwrapLambda()

    private fun KtExpression.isLogging(): Boolean = when (this) {
        is KtCallExpression -> calleeExpression?.text in PRINT_CALLS
        is KtQualifiedExpression -> selectorExpression is KtCallExpression && receiverExpression.isLogger()
        else -> false
    }

    /** `Log`, `android.util.Log`, `Timber.tag("x")`. */
    private fun KtExpression.isLogger(): Boolean = when (this) {
        is KtQualifiedExpression -> selectorExpression?.text in LOGGERS || receiverExpression.isLogger()
        else -> text in LOGGERS
    }

    private companion object {
        val HANDLER_NAME = Regex("on[A-Z]\\w*|action")
        val CLICK_MODIFIERS = setOf("clickable", "combinedClickable", "selectable", "toggleable")
        val SWITCHED_OFF = setOf("enabled=false", "readOnly=true")
        val PRINT_CALLS = setOf("print", "println")
        val LOGGERS = setOf("Log", "Timber", "Logger", "logger")
    }
}
