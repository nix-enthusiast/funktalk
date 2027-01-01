+++
title = "FunkTalk"
template = "index.html"
[extra]
entries = false
toc = false
lead = "A small language where everything is a block, on a Smalltalk VM in less than 400 KB of WebAssembly."
summary = "A small language where everything is a block, on a Smalltalk VM."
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

- **One idea for code:** functions, methods, loop bodies and error handlers are all
  `{ parameters | body }`.
- **Signs instead of keywords:** `?` and `!` are if and else, `|>` hands a value to the next
  step, and `!>` handles what went wrong on the way.
- **Processes and channels:** `&` runs a block alongside, `->` sends, `<-` receives.
- **Living images:** at the prompt everything you define stays, even sleeping processes, and
  you can save it to a file and go on elsewhere.
