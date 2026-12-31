package harness.detekt

import io.gitlab.arturbosch.detekt.api.Config
import io.gitlab.arturbosch.detekt.api.RuleSet
import io.gitlab.arturbosch.detekt.api.RuleSetProvider

class HarnessRuleSetProvider : RuleSetProvider {
    override val ruleSetId = "harness"

    override fun instance(config: Config) = RuleSet(ruleSetId, listOf(HandlerDoesNothing(config)))
}
