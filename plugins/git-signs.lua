-- The index and worktree diffs finish independently. A staged row is
-- meaningful in the editor only after we know the intervening line edits.
local red = require("red")
local git = require("controller")
local patch = require("patch")

-- The initial file-open event can precede repository discovery. Bring
-- forward the first scan, but keep the next quiet poll on its old cadence.
local next_poll
local watch = git.watch_git_directory
function git.watch_git_directory(path)
    watch(path)
    if not red.state.status_initialized and red.state.process == "" and red.state.refresh_timer == "" then
        next_poll = red.time.now() + red.state.poll_delay_ms * 2
        git.schedule_refresh()
    end
end

local finish_status = git.finish_status
function git.finish_status(code)
    local deadline = next_poll
    next_poll = nil
    finish_status(code)
    -- Keep the normal retry, pending refresh or large-repository backoff.
    if not deadline or code ~= 0 or not red.state.status_initialized or red.state.process ~= "" then return end
    local delay = deadline - red.time.now()
    if delay > red.state.poll_delay_ms then
        red.time.cancel_timeout(red.state.poll_timer)
        red.state.poll_timer = red.time.set_timeout(delay)
    end
end

-- The theme table is shared. Preserve each computed foreground before
-- another sign kind or Git process changes it.
local sign_style = git.sign_style
function git.sign_style(kind, staged)
    local style = {}
    for key, value in pairs(sign_style(kind, staged)) do style[key] = value end
    return style
end

-- Git orders hunks by file and line. Walk each file only once. A
-- replacement or removal of the staged line leaves no independent mark
-- there. The working change has priority and supplies its own glyph.
local function append_staged(signs, staged, changes)
    local files = {}
    for _, h in ipairs(changes) do
        local map = files[h.buffer_index]
        if not map then
            map = { next = 1, shift = 0 }
            files[h.buffer_index] = map
        end
        map[#map + 1] = h
    end
    for _, sign in ipairs(staged) do
        if #signs >= 400 then break end
        local map = files[sign.buffer_index]
        local visible = true
        if map then
            while map.next <= #map do
                local h = map[map.next]
                -- Empty ranges count the lines before the insertion.
                local first = h.old_start - (h.old_count == 0 and 0 or 1)
                if sign.line < first then break end
                if sign.line < first + h.old_count then
                    visible = false
                    break
                end
                map.shift = map.shift + h.new_count - h.old_count
                map.next = map.next + 1
            end
            sign.line = sign.line + map.shift
        end
        if visible then signs[#signs + 1] = sign end
    end
end

local work, index
local list_windows = git.sign_windows_loaded
function git.sign_windows_loaded(view)
    work, index = {}, {}
    list_windows(view)
    if #red.state.sign_jobs == 0 then red.ui.clear_gutter_signs("git-signs") end
end

local function complete(job, event)
    local staged = red.util.boolean(job.staged)
    local result = staged and index or work
    if event.type == "error" then
        result.failed = true
    elseif event.type == "stdout" then
        local _, count = event.line:gsub("\n", "")
        -- A partial worktree diff cannot safely locate any staged mark.
        if count >= 11999 then
            result.failed = true
        else
            result.hunks = patch.sign_hunks(event.line, job.buffers)
            if #result.hunks >= 1000 then result.failed = true end
        end
    elseif event.type == "exit" then
        result.ready = true
        result.failed = result.failed or event.code ~= 0
        if not work.ready then return end
        local signs = red.array()
        if not work.failed then
            local changes = work.hunks or {}
            signs = git.signs_from_hunks(changes, false)
            if index.ready and not index.failed and index.hunks then
                append_staged(signs, git.signs_from_hunks(index.hunks, true), changes)
            end
        end
        -- A successful diff with no changes has no stdout event.
        if index.ready then work, index = nil, nil end
        red.state.signs = signs
        if #signs == 0 then red.ui.clear_gutter_signs("git-signs")
        else red.ui.set_gutter_signs("git-signs", signs) end
    end
end

function git.sign_diff_event(event)
    if not work then return end
    for _, job in ipairs(red.state.sign_jobs) do
        if job.id == event.process_id then return complete(job, event) end
    end
end

return true
