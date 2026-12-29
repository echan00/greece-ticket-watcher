# Ticket watcher

Checks two club news pages and sends a phone notification when a new or edited
article has one of your keywords in its title or summary.

| Site | Starts (Athens time) | Keyword |
|---|---|---|
| olympiacos.org tickets | 8 January 2027 | Λεβαδειακός |
| pao.gr football news | 15 January 2027 | Ολυμπιακός |

## Set up

1. Install the free **ntfy** app (iPhone or Android), allow notifications, tap +
   and subscribe to your private topic name. Use a long random name: anyone who
   knows it can read and send alerts.
2. Create an empty **public** GitHub repository. Public matters: checks this
   frequent would use up a private repository's free minutes. Then from this
   folder:

       git init -b main
       git add -A
       git commit -m "Ticket watcher"
       git remote add origin <your repository URL>
       git push -u origin main

3. In the repository: Settings > Secrets and variables > Actions > New
   repository secret. Name `NTFY_TOPIC`, value: your topic name.
   Never put the topic name in a file here.
4. Actions tab > watch > Run workflow, with the test box ticked. Your phone
   should buzz. Then run it once without the tick to record both pages.

## Good to know

- Nothing is sent before a site's start date. The first check on that date also
  catches matching articles published since the pages were recorded, as long as
  they are still on the first page.
- It is scheduled every 5 minutes, but GitHub often starts runs late.
- After 6 failed checks in a row you get one warning.
- Change keywords or dates in `config.json`.
- To stop it: Actions tab > watch > ... > Disable workflow.
