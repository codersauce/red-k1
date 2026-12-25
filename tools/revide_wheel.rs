//! Test module for an isolated checkout of Red's Revide binary.
//! It invokes the ordinary input handler. No screen or window is opened.
use crate::{bridge::Request, grid::Grid, input::Input};
use crossterm::event::MouseEventKind;
use eframe::egui::{vec2, Context, Event, Modifiers, MouseWheelUnit, Pos2, Rect};
use red::headless::InputEvent;

#[test]
fn wheel_reports() {
    let ctx = Context::default();
    ctx.begin_pass(Default::default());
    let mut grid = Grid::new(
        &ctx,
        Rect::from_min_size(Pos2::ZERO, vec2(1000., 700.)),
        16.,
    );
    // A positive height selects point deltas. Zero selects line units.
    // Store a rational input so integer and fractional steps replay exactly.
    let trials: &[(usize, u16, i32, &[i32])] = &[
        (3, 20, 1, &[-25, -25, -25, 10, 5, 60, 180]),
        (3, 0, 1, &[3, -1, 1, -4, 0]),
        (3, 0, 120, &[30, 30, 30, 30, -240, 90, -30, 60, -60, -60]),
        (4, 0, 120, &[1, 119, 60, -60, -120, -180, -60, 240, -480]),
        (0, 16, 1, &[-8, -8, 16, 15, -15, 0]),
        (1, 16, 2, &[16, 16, -3, -16, -13, 160]),
        (3, 16, 1, &[30, -5, -47, -2, -24, 48, -96, 192]),
        (5, 24, 4, &[1, -1, 240, 239, 1, 960, -1200, 480]),
        (7, 19, 1, &[132, 1, 400, -267, 133, -1, 0]),
        (3, 0, 4, &[273, 3, -4001, -3, 256, 0, 1, 3]),
        (3, 20, 2, &[7740, 60, -24060, -60, -120]),
    ];
    let mut records = Vec::new();
    for &(lines, height, scale, steps) in trials {
        let mut input = Input::default();
        input.wheel_lines = lines;
        grid.cell.y = f32::from(height.max(1));
        let mut ticks = Vec::new();
        for &step in steps {
            let event = Event::MouseWheel {
                unit: if height == 0 {
                    MouseWheelUnit::Line
                } else {
                    MouseWheelUnit::Point
                },
                delta: vec2(0., step as f32 / scale as f32),
                modifiers: Modifiers::NONE,
            };
            let mut count: i32 = 0;
            input.events(vec![event], Modifiers::NONE, &grid, &mut |message| {
                let Request::Input(InputEvent::Mouse { event }) = message else {
                    panic!("unexpected desktop request");
                };
                count += match event.kind {
                    MouseEventKind::ScrollUp => 1,
                    MouseEventKind::ScrollDown => -1,
                    _ => panic!("unexpected mouse kind"),
                };
            });
            ticks.push(count);
        }
        records.push(format!(
            "{{\"lines\": {lines}, \"height\": {height}, \"scale\": {scale}, \"steps\": {steps:?}, \"ticks\": {ticks:?}}}"
        ));
    }
    let _ = ctx.end_pass();
    println!(
        "WHEEL_REPORTS\n[\n  {}\n]\nEND_WHEEL_REPORTS",
        records.join(",\n  ")
    );
}
