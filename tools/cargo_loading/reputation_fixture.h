// Replace only Server's world/storage API with an in-memory fixture.
// Common's INI/archetypes and Content's reputation code remain the real code.
#include "server_exports.h"
#undef SERVER_API
#define SERVER_API
