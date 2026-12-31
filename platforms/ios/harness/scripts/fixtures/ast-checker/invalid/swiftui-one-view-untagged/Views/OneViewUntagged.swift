struct OneViewUntagged: View {
    var body: some View {
        HStack {
            Button(action: save) { Image(systemName: "checkmark") }.accessibilityIdentifier("save")
            Button(action: cancel) { Image(systemName: "xmark") }
        }
    }
}
