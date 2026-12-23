//! Test fixture for the native scene Revide receives. Build as an example
//! in an isolated Red checkout. No Rust library is part of the K1 app.
#![allow(dead_code)]
#[path = "../tests/common/editor_harness.rs"]
mod harness;
#[path = "../tests/common/mock_lsp.rs"]
mod mock_lsp;

use red::{buffer::Buffer, config::Config, editor::DetachedEditorCore};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};

fn images(core: &DetachedEditorCore) -> Value {
    let pieces = core.presentation().images.into_iter().map(|image| {
        let (size, pixels) = image.rgba();
        json!({
            "area": [image.origin.0, image.origin.1, image.size.0, image.size.1],
            "uv": image.uv,
            "size": size,
            "digest": format!("{:x}", Sha256::digest(pixels)),
        })
    });
    Value::Array(pieces.collect())
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> anyhow::Result<()> {
    let cases: Vec<Value> = serde_json::from_reader(std::io::stdin())?;
    let mut output = Vec::new();
    for case in cases {
        let mut config: Config = toml::from_str(include_str!("../default_config.toml"))?;
        config.clipboard.enabled = false;
        config.lsp.enabled = false;
        config.plugins.clear();
        config.disable_ai = true;
        config.markdown_images = serde_json::from_value(case["mode"].clone())?;
        let file = case["file"].as_str().unwrap();
        let text = case["initial"].as_str().unwrap();
        let buffer = Buffer::new(Some(file.to_owned()), text.to_owned());
        let harness = harness::EditorHarness::with_config_and_size(buffer, config, 60, 18);
        let mut core = DetachedEditorCore::embedded(harness.editor).await?;
        let mut frames = vec![images(&core)];
        for event in case["events"].as_array().unwrap() {
            if event.is_array() {
                let [cols, rows] = serde_json::from_value(event.clone())?;
                core.resize(cols, rows).await?;
            } else {
                core.input(serde_json::from_value(event.clone())?).await?;
            }
            frames.push(images(&core));
        }
        core.shutdown().await;
        output.push(frames);
    }
    println!("{}", serde_json::to_string(&output)?);
    Ok(())
}
