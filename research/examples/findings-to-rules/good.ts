// The same two blocks rewritten as the findings' fix fields say (findings.out):
// "Use await Promise.all(bookingRefsFiltered.map(async (bookingRef) => {...}))" and
// "Replace `.forEach(async (credential) => {...})` with `for (const credential of ...) { ... await ... }`".
export async function reschedule(bookingRefsFiltered: any[], credentialsMap: Map<string, any>, builder: any) {
        await Promise.all(bookingRefsFiltered.map(async (bookingRef) => {
          if (bookingRef.uid) {
            if (bookingRef.type.endsWith("_calendar")) {
              const calendar = await getCalendar(credentialsMap.get(bookingRef.type));

              return calendar?.deleteEvent(
                bookingRef.uid,
                builder.calendarEvent,
                bookingRef.externalCalendarId
              );
            } else if (bookingRef.type.endsWith("_video")) {
              return deleteMeeting(credentialsMap.get(bookingRef.type), bookingRef.uid);
            }
          }
        }));
}

export async function cancelRecurring(bookingToDelete: any, updatedBookings: any[], evt: any, apiDeletes: unknown[]) {
          for (const credential of bookingToDelete.user.credentials
            .filter((credential: any) => credential.type.endsWith("_calendar"))) {
              const calendar = await getCalendar(credential);
              for (const updBooking of updatedBookings) {
                const bookingRef = updBooking.references.find((ref: any) => ref.type.includes("_calendar"));
                if (bookingRef) {
                  const { uid, externalCalendarId } = bookingRef;
                  const deletedEvent = await calendar?.deleteEvent(uid, evt, externalCalendarId);
                  apiDeletes.push(deletedEvent);
                }
              }
          }
}
