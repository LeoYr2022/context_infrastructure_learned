import { Plugin } from "@opencode/plugin"

export default Plugin.define({
  id: "windows-utf8",
  async setup(ctx) {
    if (process.platform !== "win32") return

    await ctx.shell.hook("create.before", (event) => {
      if (!/(?:^|[\\/])(?:pwsh|powershell)(?:\.exe)?$/i.test(event.shell)) return

      // OpenCode decodes piped output as UTF-8. Python chooses its pipe encoding independently.
      event.env.PYTHONIOENCODING ??= "utf-8"
      // PowerShell requires these declarations to precede executable statements.
      if (/^\s*(?:using\s|param\s*\(|\[CmdletBinding\b)/im.test(event.command)) return
      event.command = "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)\n" + event.command
    })
  },
})
