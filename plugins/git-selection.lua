-- Isolate sign styles and protect editor hunks in the bundled Git plugin.
-- The upstream modules still own the dashboard, parsing and Git arguments.
local red = require("red")
local git = require("controller")
local patch = require("patch")
local commands = require("commands")

-- The bundled script reuses a theme table for every sign. Preserve the
-- result of this calculation before another kind or Git job recolors it.
local sign_style = git.sign_style
function git.sign_style(kind, staged)
    local style = {}
    for key, value in pairs(sign_style(kind, staged)) do style[key] = value end
    return style
end

local function warn(message)
    red.ui.warn(message)
end

-- Build from the side Git will apply to. Forward staging needs old
-- context. Reverse reset and unstage need the current, new context.
local function select_hunk(hunk, target, reverse)
    local lines, out = {}, {}
    for _, line in ipairs(hunk.lines) do
        local raw = line.raw
        if line.kind == "no_newline_marker" and #lines > 0 then
            lines[#lines] = lines[#lines] .. "\n" .. raw
        elseif raw ~= "" then
            lines[#lines + 1] = raw
        end
    end

    local i, row = 1, hunk.new.start - 1
    local function take(prefix)
        local block = {}
        while lines[i] and lines[i]:sub(1, 1) == prefix do
            block[#block + 1] = lines[i]
            i = i + 1
        end
        return block
    end
    local function context(block, first, last)
        for j = first, last do out[#out + 1] = " " .. block[j]:sub(2) end
    end
    while i <= #lines do
        if lines[i]:sub(1, 1) == " " then
            out[#out + 1] = lines[i]
            row, i = row + 1, i + 1
        else
            local removed, added = take("-"), take("+")
            if #removed + #added == 0 then return nil end
            local first = math.max(1, target.first - row + 1)
            local last = math.min(#added, target.last - row + 1)
            local source = reverse and added or removed
            if first > last then
                -- A removed-only block has no visible row to select.
                context(source, 1, #source)
            else
                local whole = first == 1 and last == #added
                -- An uneven replacement has no unique row-by-row pairing.
                if not whole and #removed > 0 and #removed ~= #added then return nil end
                context(source, 1, math.min(first - 1, #source))
                for j = first, (whole and #removed or math.min(last, #removed)) do
                    out[#out + 1] = removed[j]
                end
                for j = first, last do out[#out + 1] = added[j] end
                if not whole then context(source, last + 1, #source) end
            end
            row = row + #added
        end
    end
    return patch.serialize_selected_hunk(hunk.old.start, hunk.new.start, out)
end

local function hunks(text)
    -- The bundled parser has a 12,000-row budget. Don't use a partial diff.
    local _, breaks = text:gsub("\n", "")
    if breaks >= 11999 then return nil, "Git diff too large for selected lines" end
    local files = patch.parse_patch(text).files
    if #files > 1 then return nil, "Git selection spans multiple files" end
    return files[1] or {header = {}, hunks = {}}
end

-- A Visual selection refers to worktree rows. The new side of a cached
-- diff refers to the index, which can have different line numbers.
local function index_rows(text, target)
    local file, err = hunks(text)
    if not file then return nil, err end
    local shift = 0
    for _, h in ipairs(file.hunks) do
        local first = h.new.start - (h.new.count > 0 and 1 or 0)
        if first > target.last then break end
        if first + h.new.count > target.first then
            return nil, "Selection overlaps unstaged changes"
        end
        shift = shift + h.old.count - h.new.count
    end
    return {first = target.first + shift, last = target.last + shift}
end

-- Keep the complete hunk and its context in Normal mode, including deletions.
-- A textual reset must not undo a separate executable-bit change.
local function whole_hunk(file, row)
    for _, hunk in ipairs(file.hunks) do
        local first = hunk.new.start - 1
        if row >= first and row < first + hunk.new.count then
            local result = {}
            for _, line in ipairs(file.header) do
                if not line:match("^old mode ") and not line:match("^new mode ") then
                    result[#result + 1] = line
                end
            end
            result[#result + 1] = hunk.header
            for _, line in ipairs(hunk.lines) do result[#result + 1] = line.raw end
            return table.concat(result, "\n")
        end
    end
    return nil, "No Git hunk under cursor"
end

local function select_patch(text, target, reverse, whole)
    local file, err = hunks(text)
    if not file then return nil, err end
    if whole then return whole_hunk(file, target.first) end
    -- A line command must never copy a mode change or rename into the
    -- selected patch. Keep the two file names with Git's original quoting.
    local result = {}
    for _, raw in ipairs(file.header) do
        if raw:sub(1, 4) == "--- " or raw:sub(1, 4) == "+++ " then
            if raw:sub(5) == "/dev/null" then return nil, "Select an existing tracked file" end
            result[#result + 1] = raw
        end
    end
    if #result ~= 2 then return nil, "No Git changes in selected lines" end
    for _, hunk in ipairs(file.hunks) do
        local part = select_hunk(hunk, target, reverse)
        if not part then return nil, "Select the entire replacement before applying it" end
        if part ~= "" then result[#result + 1] = part end
    end
    if #result == 2 then return nil, "No Git changes in selected lines" end
    return table.concat(result, "\n")
end

-- Retain one request per command, instead of putting a later answer in
-- the dashboard's shared hunk slot. A dialog closes the original selection.
local function current(target, require_selection, resume)
    red.editor.windows(function(view)
        for _, w in ipairs(view.windows) do
            if w.active and w.window_id == target.window and w.document_id == target.document
                and w.revision == target.revision and type(w.buffer_path) == "string"
                and (not target.path or target.path == w.buffer_path) then
                target.path = w.buffer_path
                if target.whole then
                    if w.cursor.y == target.first then return resume() end
                    return warn("Git target changed. Select the lines again.")
                end
                if not require_selection then return resume() end
                red.editor.selection(function(sel)
                    if red.util.present(sel) and sel.buffer_index == w.buffer_index
                        and sel.start.y == target.first and sel["end"].y == target.last then
                        return resume()
                    end
                    warn("Git selection changed. Select the lines again.")
                end)
                return
            end
        end
        warn("Git target changed. Select the lines again.")
    end)
end

local function run(args, input, resume)
    local id = red.process.spawn {
        command = git.program, cwd = red.util.text(red.state.root, "."),
        args = args, stdin = input, raw_output = true,
    }
    local output, failed = "", false
    red.on("process:" .. id, function(_, event)
        if event.type == "stdout" then output = event.line end
        if event.type == "error" then failed = true end
        if event.type == "exit" then resume(failed and -1 or event.code, output) end
    end)
end

local function diff(action, path, text, resume, failed)
    local args = commands.hunk_diff_args(action, path)
    if text then args = {"diff", "--no-index", "--no-ext-diff", "--unified=3", "--", path, "-"} end
    table.insert(args, 1, "--literal-pathspecs")
    table.insert(args, 3, "--no-textconv")
    run(args, text, function(code, output)
        if code ~= 0 and not (text and code == 1) then
            if failed then return failed() end
            return warn("Could not read the selected Git changes")
        end
        resume(output)
    end)
end

local function rejected(target)
    if target.whole then return red.ui.message("Git rejected the selected patch; refresh and try again") end
    warn("Git rejected the selected patch. Select the lines again.")
end

-- A successful dry run doesn't prove the original selection is current.
-- Git may find the same context elsewhere after another writer moves it.
local function apply(target, action, part, read, original)
    local input = part .. "\n"
    local check = commands.apply_hunk_args(action)
    table.insert(check, "--check")
    run(check, input, function(code)
        if code ~= 0 then return rejected(target) end
        read(function(latest)
            if latest ~= original then return warn("Git changes moved. Select the lines again.") end
            current(target, action ~= "reset", function()
                run(commands.apply_hunk_args(action), input, function(result)
                    if result ~= 0 then rejected(target) end
                    git.force_refresh()
                end)
            end)
        end)
    end)
end

local function prepare(action, target, rows, text, mapping)
    local path = git.repository_path(target.path)
    local function read(ready)
        diff(action, text and target.path or path, text, ready)
    end
    local function recheck(ready)
        -- Unstaging depends on both diffs. A worktree-only change can
        -- move the cursor's index row without changing the cached patch.
        if not mapping then return read(ready) end
        diff("next", path, nil, function(latest)
            if latest ~= mapping then return warn("Git changes moved. Select the lines again.") end
            read(ready)
        end)
    end
    read(function(output)
        local source = text and patch.normalize_unsaved(output, path) or output
        local part, reason = select_patch(source, rows, action ~= "stage", target.whole)
        if not part then return warn(reason) end
        current(target, true, function()
            if action ~= "reset" then return apply(target, action, part, recheck, output) end
            local title = "Reset hunk"
            local function confirm(item)
                if item.id == "accept" then apply(target, action, part, recheck, output) end
            end
            red.ui.open_confirm(title, "This cannot be undone by Red.", { selected = confirm },
                { accept_label = title, cancel_label = "Cancel", destructive = true, check_git_hunk = true })
        end)
    end)
end

local function selected(action, target)
    local resolve = "Resolve unsaved or conflicting changes before changing selected lines"
    if target.conflict then return warn(resolve) end
    current(target, true, function()
        if target.dirty and action ~= "stage" then
            if target.whole and action == "unstage" then
                -- Report an empty index without trying to translate an
                -- unsaved buffer position into an index row.
                return diff(action, git.repository_path(target.path), nil, function(text)
                    warn(text == "" and "No Git hunk under cursor" or resolve)
                end)
            end
            return warn(resolve)
        end
        if action == "unstage" then
            -- Navigation diffs omit context, so only real edits affect the map.
            diff("next", git.repository_path(target.path), nil, function(text)
                local rows, reason = index_rows(text, target)
                if not rows then return warn(reason) end
                prepare(action, target, rows, nil, text)
            end)
        elseif target.dirty then
            red.buffers.text(function(event) prepare(action, target, target, event.text) end)
        else
            prepare(action, target, target)
        end
    end)
end

-- The command acknowledgement precedes the Git reply. Do not move the
-- cursor here. The host checks the request, document and caret first.
local function navigate(target, forward, finish)
    local function failed() finish(target.sequence, -2) end
    diff("next", git.repository_path(target.path), nil, function(text)
        local file = hunks(text)
        if not file then return failed() end
        local row = -1
        for _, hunk in ipairs(file.hunks) do
            local line = hunk.new.start - 1
            if forward and line > target.line then
                row = line
                break
            end
            if not forward and line < target.line then row = line end
        end
        finish(target.sequence, row)
    end, failed)
end

return function(registry, finish)
    for _, name in ipairs({"GitHunkNext", "GitHunkPrevious"}) do
        local command = registry[name]
        local original = command.run
        command.run = function(ctx, target)
            if type(target) == "table" and target.sequence then
                return navigate(target, name == "GitHunkNext", finish)
            end
            return original(ctx, target)
        end
    end
    for name, action in pairs({GitHunkStage = "stage", GitHunkUnstage = "unstage", GitHunkReset = "reset"}) do
        local command = registry[name]
        local normal = command.run
        command.run = function(ctx, target)
            if type(target) == "table" and target.document then return selected(action, target) end
            return normal(ctx)
        end
    end
end
