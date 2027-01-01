+++
title = "FunkTalk"
template = "index.html"
[extra]
disableShortcuts = true         # this page has no header that they could open
entries = false
toc = false
summary = "A small language where everything is a block, on a Smalltalk VM."
arc_title = "FunkTalk"
arc_tagline = "A small language where everything is a block"
hero_image = "assets/disco.webp"
hero_alt = "A mirror ball lies in a pond between water lilies, with the sky in its mirrors"
hero_author = "Peyman Shojaei"
hero_source = "https://unsplash.com/photos/tm3opN8Azi4"

# At the left. The text shows up when you point at the name.
[[extra.claims]]
name = "One Idea"
body = "Functions, methods, loop bodies and error handlers are all the same thing: { parameters | body }."

[[extra.claims]]
name = "Signs, Not Keywords"
body = "? and ! are if and else, |> hands a value to the next step, and !> handles what went wrong on the way."

[[extra.claims]]
name = "Processes"
body = "& runs a block alongside. -> sends it something, and <- waits for its answer."

[[extra.claims]]
name = "Living Images"
body = "Everything you define stays, even sleeping processes. Save it to a file and go on elsewhere."

[[extra.claims]]
name = "Small"
body = "The VM is less than 400 KB of WebAssembly, and its memory never grows past what you gave it."

# At the right
[[extra.links]]
name = "Try It!"
path = "try.md"

[[extra.links]]
name = "The Tour"
path = "portals/tour/_index.md"

[[extra.links]]
name = "The Language"
path = "portals/language/_index.md"

[[extra.links]]
name = "Inside FunkTalk"
path = "portals/inside/_index.md"

[[extra.links]]
name = "Source Code"
url = "https://github.com/nix-enthusiast/funktalk"
+++

Press **Run**. The program is compiled and runs in this page, without a server.

```funk,name=Program
fib: { n | n < 2 ? n ! fib(n - 1) + fib(n - 2) }
print((1..12).map({ n | fib(n) }))

{ "forty-two".number } |> { n | print(n) } !> NumberError { e | print("sorry:", e.text) }

{ "tea is ready" } & kettle
print("waiting...")
print(<- kettle)
```
