# AI Guardrails — Inlärda mönster

Dokumenterade misstag och deras förebyggande regler. Uppdatera denna fil när nya mönster uppstår. Max 20 poster.

1. Kolla alltid om en tool/funktion redan finns innan du skapar en ny.
2. Verifiera output-format från ett verktyg innan du kedjar det till nästa.
3. Anta aldrig att API:er stödjer batch-operationer — kolla först.
4. Om ett arbetsflöde misslyckas mitt i, spara mellanresultat innan retry.
5. Läs hela uppgiftsbeskrivningen innan du börjar — skumma inte.
6. Fråga om oklarheter istället för att anta.
7. Re-läs alltid en fil efter edit för att verifiera att ändringarna tillämpades korrekt.
8. SQLite-connections måste stängas korrekt — använd async context managers.
9. Python async-funktioner måste awaitas — anropa dem inte synkront.
10. Git-operationer: kolla branch-state innan modifiering (clean working tree, rätt branch).
