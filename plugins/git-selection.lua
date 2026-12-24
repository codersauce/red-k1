-- Isolate sign styles and protect Visual actions in the bundled Git plugin.
-- The upstream modules still own the dashboard and Normal commands.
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

local function select_patch(text, target, reverse)
    local file, err = hunks(text)
    if not file then return nil, err end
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

local function diff(action, path, text, resume)
    local args = commands.hunk_diff_args(action, path)
    if text then args = {"diff", "--no-index", "--no-ext-diff", "--unified=3", "--", path, "-"} end
    table.insert(args, 1, "--literal-pathspecs")
    table.insert(args, 3, "--no-textconv")
    run(args, text, function(code, output)
        if code ~= 0 and not (text and code == 1) then
            return warn("Could not read the selected Git changes")
        end
        resume(output)
    end)
end

-- A successful dry run doesn't prove the original selection is current.
-- Git may find the same context elsewhere after another writer moves it.
local function apply(target, action, part, read, original)
    local input = part .. "\n"
    local check = commands.apply_hunk_args(action)
    table.insert(check, "--check")
    run(check, input, function(code)
        if code ~= 0 then return warn("Git rejected the selected patch. Select the lines again.") end
        read(function(latest)
            if latest ~= original then return warn("Git changes moved. Select the lines again.") end
            current(target, action ~= "reset", function()
                run(commands.apply_hunk_args(action), input, function(result)
                    if result ~= 0 then warn("Git rejected the selected patch. Select the lines again.") end
                    git.force_refresh()
                end)
            end)
        end)
    end)
end

local function prepare(action, target, rows, text)
    local path = git.repository_path(target.path)
    local function read(ready)
        diff(action, text and target.path or path, text, ready)
    end
    read(function(output)
        local source = text and patch.normalize_unsaved(output, path) or output
        local part, reason = select_patch(source, rows, action ~= "stage")
        if not part then return warn(reason) end
        current(target, true, function()
            if action ~= "reset" then return apply(target, action, part, read, output) end
            git.open_action_confirmation("Reset hunk", "This cannot be undone by Red.", function(item)
                if item.id == "accept" then apply(target, action, part, read, output) end
            end, true)
        end)
    end)
end

local function selected(action, target)
    if target.conflict or (target.dirty and action ~= "stage") then
        return warn("Resolve unsaved or conflicting changes before changing selected lines")
    end
    current(target, true, function()
        if action == "unstage" then
            -- Navigation diffs omit context, so only real edits affect the map.
            diff("next", git.repository_path(target.path), nil, function(text)
                local rows, reason = index_rows(text, target)
                if not rows then return warn(reason) end
                prepare(action, target, rows)
            end)
        elseif target.dirty then
            red.buffers.text(function(event) prepare(action, target, target, event.text) end)
        else
            prepare(action, target, target)
        end
    end)
end

return function(registry)
    for name, action in pairs({GitHunkStage = "stage", GitHunkUnstage = "unstage", GitHunkReset = "reset"}) do
        local command = registry[name]
        local normal = command.run
        command.run = function(ctx, target)
            if type(target) == "table" and target.document then return selected(action, target) end
            return normal(ctx)
        end
    end
end
