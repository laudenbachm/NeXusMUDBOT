"""
NeXusMUDBOT - Login Sequence Engine
Handles the configurable BBS login flow and always-respond prompts.

Two types of prompt handling:
  - login_sequence: Steps matched in order. Each fires once as we advance
    through the login process (enter username, password, navigate to game, etc.)
  - always_respond: Prompts answered EVERY time they appear, anywhere in the
    session. Used for things like "(N)onstop, (Q)uit, or (C)ontinue?" that
    can appear multiple times during login AND while in-game.

Adding or removing steps requires only a config.cfg change — no code changes.

Version: 2026.03.29 6:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
import re
from configparser import ConfigParser
from typing import List, Optional, Tuple

logger = logging.getLogger('mudbot.login')


class LoginSequence:
    """
    Drives the BBS login process using steps defined in config.cfg.
    Also manages always-respond prompts checked on every incoming line.
    """

    def __init__(self, config: ConfigParser):
        self.config = config

        # Pull substitution values from config
        self.bot_username  = config.get('bbs',  'bot_username')
        self.bot_password  = config.get('bbs',  'bot_password')
        self.game_name     = config.get('game', 'name')
        self.enter_command = config.get('game', 'enter_command', fallback='E')

        # Load both prompt lists from config
        self.login_steps:    List[Tuple[str, str]] = self._load_login_steps()
        self.always_respond: List[Tuple[str, str]] = self._load_always_respond()

        # Tracks where we are in the login sequence
        self.current_step: int  = 0
        self.logged_in:    bool = False

        logger.info(
            f"Login sequence loaded: {len(self.login_steps)} steps, "
            f"{len(self.always_respond)} always-respond prompt(s)."
        )

    # -------------------------------------------------------------------------
    # Config Loading
    # -------------------------------------------------------------------------

    def _substitute(self, text: str) -> str:
        """Replace {placeholders} in a response string with real config values."""
        return (
            text
            .replace('{username}',      self.bot_username)
            .replace('{password}',      self.bot_password)
            .replace('{game_name}',     self.game_name)
            .replace('{enter_command}', self.enter_command)
        )

    def _load_login_steps(self) -> List[Tuple[str, str]]:
        """
        Read all step_N keys from [login_sequence] and return them sorted
        by their number. Format of each value: "prompt_text|response".

        Any number of steps is supported. Add step_5, step_6, etc. in
        config.cfg without touching any code.
        """
        steps = []

        if not self.config.has_section('login_sequence'):
            logger.warning("No [login_sequence] section found in config.cfg.")
            return steps

        # Collect keys that match step_N pattern and sort numerically
        step_keys: List[Tuple[int, str]] = []
        for key in self.config.options('login_sequence'):
            match = re.match(r'^step_(\d+)$', key)
            if match:
                step_keys.append((int(match.group(1)), key))
        step_keys.sort()

        for _, key in step_keys:
            value = self.config.get('login_sequence', key)

            if '|' not in value:
                logger.warning(f"Login step '{key}' has no '|' separator — skipping.")
                continue

            prompt, response = value.split('|', 1)
            # Substitute placeholders in BOTH the prompt and the response
            sub_prompt = self._substitute(prompt.strip())
            steps.append((sub_prompt, self._substitute(response.strip())))
            logger.debug(f"  Login step {key}: watching for '{sub_prompt}'")

        return steps

    def _load_always_respond(self) -> List[Tuple[str, str]]:
        """
        Read all prompt_N keys from [always_respond] and return them sorted.
        These are answered on every matching line regardless of login state.
        """
        prompts = []

        if not self.config.has_section('always_respond'):
            return prompts

        prompt_keys: List[Tuple[int, str]] = []
        for key in self.config.options('always_respond'):
            match = re.match(r'^prompt_(\d+)$', key)
            if match:
                prompt_keys.append((int(match.group(1)), key))
        prompt_keys.sort()

        for _, key in prompt_keys:
            value = self.config.get('always_respond', key)

            if '|' not in value:
                logger.warning(f"Always-respond '{key}' has no '|' separator — skipping.")
                continue

            prompt, response = value.split('|', 1)
            # Substitute placeholders in BOTH the prompt and the response
            prompts.append((self._substitute(prompt.strip()), self._substitute(response.strip())))
            logger.debug(f"  Always-respond: watching for '{prompt.strip()}'")

        return prompts

    # -------------------------------------------------------------------------
    # Runtime Matching
    # -------------------------------------------------------------------------

    def check_always_respond(self, clean_line: str) -> Optional[str]:
        """
        Check whether this line matches any always-respond prompt.
        Returns the response string if matched, None otherwise.

        Called on EVERY line of input — during login and in-game.
        The (N)onstop prompt lives here so the bot responds every time it
        appears, not just the first time.
        """
        for prompt, response in self.always_respond:
            if prompt.lower() in clean_line.lower():
                logger.debug(f"Always-respond hit: '{prompt}' -> '{response}'")
                return response
        return None

    def check_login_step(self, clean_line: str) -> Optional[str]:
        """
        Check whether the CURRENT login step's prompt appears in this line.
        If matched, advances to the next step and returns the response to send.
        Returns None if not matched or if login is already complete.
        """
        if self.logged_in or self.current_step >= len(self.login_steps):
            return None

        prompt, response = self.login_steps[self.current_step]

        if prompt.lower() in clean_line.lower():
            step_num   = self.current_step + 1
            step_total = len(self.login_steps)
            logger.info(
                f"Login step {step_num}/{step_total}: "
                f"matched '{prompt}' -> sending response"
            )
            self.current_step += 1

            # Mark login complete after the final step
            if self.current_step >= len(self.login_steps):
                self.logged_in = True
                logger.info("Login sequence complete — bot is now in-game.")

            return response

        return None

    def reset(self):
        """Reset login state to the beginning (called on reconnect)."""
        self.current_step = 0
        self.logged_in    = False
        logger.info("Login sequence reset for reconnection.")
