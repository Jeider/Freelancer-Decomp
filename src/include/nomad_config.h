// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

#pragma once

// Nomad Legacy Engine (FREELANCER_ADOXA / FREELANCER_MOD_PLUGINS / FREELANCER_LANGUAGE): nomad_legacy_engine.ini next to
// freelancer.exe. Retail has no such file: its plugins were DLLs listed in dacom.ini [Libraries],
// and a translated build was a second, byte-patched exe. See docs/adoxa.md, docs/language.md.
//
//   [Plugins]          one key per built-in plugin, 1 = on (missing = off)
//   [Language]         language = ru          (the -lang:xx command line switch wins)
//   [Language.ru]      per-language keys: freelancer_ini, resources, plugin texts
//   [Voice.en]         per-voice-language keys: data_overlay ({difficulty} expands), see docs/language.md
//
// Values are read once and cached; the file is optional.

#include "common_exports.h"

// [Plugins] Name (case-insensitive), as a 0/1 switch.
COMMON_API bool __cdecl NomadPluginEnabled(char const* Name);

// Any section/key of nomad_legacy_engine.ini; Default when missing.
COMMON_API int __cdecl NomadConfigInt(char const* Section, char const* Key, int Default);
COMMON_API float __cdecl NomadConfigFloat(char const* Section, char const* Key, float Default);
COMMON_API unsigned __cdecl NomadConfigString(char const* Section, char const* Key, char const* Default,
                                            char* Out, unsigned OutSize);

// The active language code ("ru", "en", ...; empty when none is configured).
COMMON_API char const* __cdecl NomadLegacyLanguage();

// [Language.<code>] Key of the active language; Default when missing (or no language is set).
COMMON_API unsigned __cdecl NomadLegacyLanguageString(char const* Key, char const* Default, char* Out,
                                              unsigned OutSize);

// [Language] voice (-voice:xx): the voice-over language; the interface language when not set.
COMMON_API char const* __cdecl NomadLegacyVoice();

// [Language] difficulty (-difficulty:xx), lower case; "normal" when not set.
COMMON_API char const* __cdecl NomadDifficulty();

// [Voice.<code>] Key of the active voice-over language; Default when missing (or none is set).
COMMON_API unsigned __cdecl NomadLegacyVoiceString(char const* Key, char const* Default, char* Out,
                                           unsigned OutSize);

// The directory freelancer.exe runs from, with a trailing backslash.
COMMON_API char const* __cdecl NomadExeDirectory();
