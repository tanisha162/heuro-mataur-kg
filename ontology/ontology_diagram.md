# Mataur Ontology Diagram

```mermaid
classDiagram
  Village --> Parcel : belongsToVillage
  Parcel --> Landholder : hasRecordedLandholder
  Village <-- Infrastructure : nearVillage
  Village <-- WeatherObservation : observedAtVillage
  Infrastructure <|-- Road
  Infrastructure <|-- RailwayStation
  Infrastructure <|-- RailwayLine
  Infrastructure <|-- Waterway
  ProvenanceRecord --> Dataset : describes
```

Core entities:

- `Village`: Mataur, LGD/village code `118661`
- `Parcel`: Khasra `798`, Khata `00155`, area `0.025` hectares
- `Landholder`: account-holder names recorded for Khasra `798`; the public record is an uncertified copy
- `Infrastructure`: OSM roads, railways, and waterways
- `WeatherObservation`: NASA POWER daily observations
- `ProvenanceRecord`: source URL, raw file, and status

Status vocabulary:

- `verified`: live API or pre-verified official/reference value
- `estimated`: computed or fallback value
- `unavailable_pending_portal`: CAPTCHA-protected portal field awaiting manual extraction
- `reference_metadata`: source metadata recorded without downstream extraction
