const std = @import("std");
fn next(t: *std.zig.Tokenizer) std.zig.Token {
    while (true) {
        const token = t.next();
        switch (token.tag) {
            .doc_comment, .container_doc_comment => continue,
            else => return token,
        }
    }
}
fn compare(name: []const u8, before: [:0]const u8, after: [:0]const u8) !void {
    var a = std.zig.Tokenizer.init(before);
    var b = std.zig.Tokenizer.init(after);
    var count: usize = 0;
    while (true) {
        const x = next(&a);
        const y = next(&b);
        try std.testing.expectEqual(x.tag, y.tag);
        try std.testing.expectEqualStrings(before[x.loc.start..x.loc.end], after[y.loc.start..y.loc.end]);
        if (x.tag == .eof) break;
        count += 1;
    }
    std.debug.print("{s}: {d} non-comment tokens identical\n", .{name, count});
}
test "non-comment tokens match recorded baseline" {
    try compare("bindings/napi/ForkChoice.zig", @embedFile("before/bindings/napi/ForkChoice.zig"), @embedFile("after/bindings/napi/ForkChoice.zig"));
    try compare("src/fork_choice/distinct_votes.zig", @embedFile("before/src/fork_choice/distinct_votes.zig"), @embedFile("after/src/fork_choice/distinct_votes.zig"));
    try compare("src/fork_choice/fast_confirmation.zig", @embedFile("before/src/fork_choice/fast_confirmation.zig"), @embedFile("after/src/fork_choice/fast_confirmation.zig"));
    try compare("src/fork_choice/head.zig", @embedFile("before/src/fork_choice/head.zig"), @embedFile("after/src/fork_choice/head.zig"));
    try compare("src/fork_choice/proposer_head.zig", @embedFile("before/src/fork_choice/proposer_head.zig"), @embedFile("after/src/fork_choice/proposer_head.zig"));
    try compare("src/fork_choice/root.zig", @embedFile("before/src/fork_choice/root.zig"), @embedFile("after/src/fork_choice/root.zig"));
    try compare("src/fork_choice/store.zig", @embedFile("before/src/fork_choice/store.zig"), @embedFile("after/src/fork_choice/store.zig"));
    try compare("src/fork_choice/store_test.zig", @embedFile("before/src/fork_choice/store_test.zig"), @embedFile("after/src/fork_choice/store_test.zig"));
}
