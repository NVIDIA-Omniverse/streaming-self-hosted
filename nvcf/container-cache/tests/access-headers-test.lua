-- SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
-- SPDX-License-Identifier: Apache-2.0

-- Run from container-cache with luajit tests/access-headers-test.lua
local response = { status = 403, headers = {
    ["x-amz-request-id"] = "abc",
    ["Connection"] = { "close", "X-Hop" },
    ["x-hop"] = "local",
    ["transfer-encoding"] = "chunked",
    ["Content-Length"] = "42",
    ["Content-Encoding"] = "gzip",
    ["Content-MD5"] = "1B2M2Y8AsgTpgAmY7PhCfg==",
    ["Content-Range"] = "bytes 0-10/42",
    ["Digest"] = "sha-256=abc",
    ["Content-Digest"] = "sha-256=:abc:",
    ["Repr-Digest"] = "sha-256=:abc:",
    ["x-amz-checksum-sha256"] = "abc",
    ["X-Amz-Checksum-CRC32"] = "def",
} }
package.loaded["resty.lock"] = {}
package.loaded["resty.http"] = {
    new = function() return { request_uri = function() return response end } end,
}

local sent = {}
local proxy = setmetatable({}, {
    __newindex = function(_, name, value) sent[name] = value end,
})
local exited
_G._UNIT_TEST = true
_G.ngx = {
    HTTP_FORBIDDEN = 403,
    header = proxy,
    var = { scheme = "https", host = "example.org", request_uri = "/object", request_method = "GET" },
    req = {
        get_method = function() return "GET" end,
        get_uri_args = function() return {} end,
        get_headers = function() return { Authorization = "test" } end,
    },
    now = os.time,
    log = function() end,
    exit = function(status) exited = status end,
}

local access = dofile("deploy/files/lua/lua-access.lua")
access.handle_request()
assert(exited == 403 and ngx.status == 403)
assert(ngx.header == proxy, "403 replaced the response header proxy")
assert(sent["x-amz-request-id"] == "abc")
assert(not sent["x-hop"] and not sent.Connection and not sent["transfer-encoding"] and not sent["Content-Length"])
assert(
    not sent["Content-Encoding"]
        and not sent["Content-MD5"]
        and not sent["Content-Range"]
        and not sent["Digest"]
        and not sent["Content-Digest"]
        and not sent["Repr-Digest"]
        and not sent["x-amz-checksum-sha256"]
        and not sent["X-Amz-Checksum-CRC32"],
    "403 copied discarded-body headers"
)

sent = {}
response.headers = {}
access.handle_request()
assert(next(sent) == nil)
response.status = 200
exited = nil
access.handle_request()
assert(not exited)
ngx.header.retry_after = "60"
assert(sent.retry_after == "60")
print("PASS: response headers survive a forbidden request")
