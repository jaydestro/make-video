# Azure Cosmos DB to Microsoft Fabric

## Watch version 3

A two-minute walkthrough of mirroring a network-restricted Azure Cosmos DB account into Microsoft Fabric, covering firewall rules and the virtual network data gateway.

**[Watch the video](v3/video.mp4?raw=true)** · [English captions (WebVTT)](v3/captions.vtt) · [Thumbnail](v3/thumbnail.png)

The original video, captions and thumbnail are kept together in `v3/`. The video is 1920x1080 with H.264 video and AAC audio.

## Diagram treatment

![A dashed connection test reaches Azure Cosmos DB through a private endpoint. A separate solid cyan path carries ongoing replication through Fabric Replicator to Microsoft Fabric.](routes.jpg)

The distinction that matters in this [Microsoft Learn walkthrough](https://learn.microsoft.com/en-us/fabric/mirroring/azure-cosmos-db-private-network) is **when** each path is used. Keep the endpoints fixed. Trace the dashed line from the gateway when the narrator describes testing the connection; then follow the solid line from the account when replication begins. Use the same labels above the caption area in a vertical layout. The neutral, labeled gateway symbol is intentional: Azure VPN Gateway and Azure Service Fabric are different products.

To try the same treatment on a new video:

```text
/make-video yolo https://learn.microsoft.com/en-us/fabric/mirroring/azure-cosmos-db-private-network theme pack: azure-cosmos-db appearance: dark
```

Change `dark` to `light` for a white canvas with navy labels and blue connectors; keep the same icons and narration. The explicit pack works even if the workspace normally uses another theme. The [shipped theme](../../.github/skills/make-video/references/theme-azure-cosmos-db.md) has both palettes, type, motion and review checks. This is an illustrative diagram, not a tenant capture or an official Microsoft video.

**Artwork and rights:** `routes.jpg` is a still of an original training diagram. The unchanged Cosmos DB and private endpoint icons come from the [Azure Architecture Center](https://learn.microsoft.com/en-us/azure/architecture/icons/); the Fabric ribbon comes from the [Microsoft Fabric icon collection](https://learn.microsoft.com/en-us/fabric/fundamentals/icons). Their respective terms permit use in architectural diagrams, training materials and documentation. Microsoft retains rights in its marks; the repository's MIT license does not relicense them. Obtain individual icons from the official collections, not by cropping the still. No font files, source icon packs or third-party footage are included.
