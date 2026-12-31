# Localization Rules

Common contract for L10N; platform files name concrete APIs.

- All user-visible labels, headings, errors and accessibility strings use localized resources; one owner
  per string, no duplicate copy.
- Descriptive prefixed keys `<screen>_<component>_<type>`; align equivalent keys across platforms when
  practical.
- Plural mechanisms for counts and resource format arguments for dynamic content; no manual pluralization
  or concatenation.
- Every non-text interactive element has a localized accessibility description.

The full-source bundle runs the platform localization checker. Review only semantic ownership, naming,
plural/format behavior and accessible labels the change affects; approval belongs to the workflow.
