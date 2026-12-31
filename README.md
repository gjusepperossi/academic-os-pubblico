# Academic OS

Academic OS turns scattered lecture materials (notes, transcripts, slides, photos) into structured study handouts in Word.
The code and prompts are written mostly in Italian.

## What it does

- Sorts new files on Google Drive by subject and lesson.
- Extracts the content of each source with a dedicated AI agent.
- Writes one handout per lesson and checks it against the original sources.
- Retrieves the current text of Italian legal codes from the official Normattiva service.
- Tracks progress in a private Google Apps Script dashboard.

## Layout

| Path | Content |
|---|---|
| `.claude/agents/` | Agents: sorting, reading, research, writing, review |
| `.claude/skills/` | The processing workflow and an environment self-test |
| `.claude/hooks/` | Guard rails, for example no deleting or sharing of files |
| `google/` | Apps Script engine and dashboard |
| `scripts/` | Source preparation, coverage checks, Word generation, legal codes |
| `setup.sh` | Setup of the cloud environment |

## Requirements

A Claude subscription with Claude Code and a Google account. The personal writing prompts and study materials are not included.

Built with the help of Claude.
