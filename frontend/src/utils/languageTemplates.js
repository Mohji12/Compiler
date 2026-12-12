/**
 * Monaco language ids and starter templates keyed by Judge0 language name patterns.
 */

const TEMPLATES = {
  python: `print("Hello from btcCode Studio")
print(10 + 20)
`,
  java: `public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from btcCode Studio");
        System.out.println(10 + 20);
    }
}
`,
  c: `#include <stdio.h>

int main(void) {
    printf("Hello from btcCode Studio\\n");
    printf("%d\\n", 10 + 20);
    return 0;
}
`,
  cpp: `#include <iostream>

int main() {
    std::cout << "Hello from btcCode Studio" << std::endl;
    std::cout << 10 + 20 << std::endl;
    return 0;
}
`,
  javascript: `console.log("Hello from btcCode Studio");
console.log(10 + 20);
`,
  typescript: `const message: string = "Hello from btcCode Studio";
console.log(message);
console.log(10 + 20);
`,
  php: `<?php
echo "Hello from btcCode Studio\\n";
echo 10 + 20;
echo "\\n";
`,
  go: `package main

import "fmt"

func main() {
    fmt.Println("Hello from btcCode Studio")
    fmt.Println(10 + 20)
}
`,
  rust: `fn main() {
    println!("Hello from btcCode Studio");
    println!("{}", 10 + 20);
}
`,
  csharp: `using System;

class Program {
    static void Main() {
        Console.WriteLine("Hello from btcCode Studio");
        Console.WriteLine(10 + 20);
    }
}
`,
  ruby: `puts "Hello from btcCode Studio"
puts 10 + 20
`,
  kotlin: `fun main() {
    println("Hello from btcCode Studio")
    println(10 + 20)
}
`,
  swift: `print("Hello from btcCode Studio")
print(10 + 20)
`,
  scala: `object Main {
  def main(args: Array[String]): Unit = {
    println("Hello from btcCode Studio")
    println(10 + 20)
  }
}
`,
  r: `cat("Hello from btcCode Studio\\n")
cat(10 + 20, "\\n")
`,
  bash: `echo "Hello from btcCode Studio"
echo $((10 + 20))
`,
  sql: `SELECT 'Hello from btcCode Studio' AS message;
SELECT 10 + 20 AS result;
`,
  default: `// Write your code here
`,
}

const MONACO_MAP = [
  { test: /python/i, monaco: 'python', key: 'python' },
  { test: /javascript|node\.?js/i, monaco: 'javascript', key: 'javascript' },
  { test: /typescript/i, monaco: 'typescript', key: 'typescript' },
  { test: /\bc\+\+|cpp|g\+\+/i, monaco: 'cpp', key: 'cpp' },
  { test: /\bc\b(?!\+)|gcc|clang/i, monaco: 'c', key: 'c' },
  { test: /java(?!script)/i, monaco: 'java', key: 'java' },
  { test: /php/i, monaco: 'php', key: 'php' },
  { test: /\bgo\b|golang/i, monaco: 'go', key: 'go' },
  { test: /rust/i, monaco: 'rust', key: 'rust' },
  { test: /c#|csharp|\.net/i, monaco: 'csharp', key: 'csharp' },
  { test: /ruby/i, monaco: 'ruby', key: 'ruby' },
  { test: /kotlin/i, monaco: 'kotlin', key: 'kotlin' },
  { test: /swift/i, monaco: 'swift', key: 'swift' },
  { test: /scala/i, monaco: 'scala', key: 'scala' },
  { test: /\br\b|rscript/i, monaco: 'r', key: 'r' },
  { test: /bash|shell|sh\b/i, monaco: 'shell', key: 'bash' },
  { test: /sql|sqlite|postgres|mysql/i, monaco: 'sql', key: 'sql' },
  { test: /plain.?text|text/i, monaco: 'plaintext', key: 'default' },
]

export function resolveLanguageMeta(languageName = '') {
  const match = MONACO_MAP.find((entry) => entry.test.test(languageName))
  if (!match) {
    return {
      monaco: 'plaintext',
      templateKey: 'default',
      template: TEMPLATES.default,
    }
  }

  return {
    monaco: match.monaco,
    templateKey: match.key,
    template: TEMPLATES[match.key] || TEMPLATES.default,
  }
}

export function getStarterTemplate(languageName) {
  return resolveLanguageMeta(languageName).template
}

export function getMonacoLanguage(languageName) {
  return resolveLanguageMeta(languageName).monaco
}

export { TEMPLATES }
