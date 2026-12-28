// From cal.com 820d7fa87e0c824c5dee8082a33efadb1a2566f7 (PR 8087 head), packages/trpc/server/routers/viewer/bookings.tsx lines 553-567,
// and packages/features/bookings/lib/handleCancelBooking.ts lines 458-470, wrapped in functions so they parse.
// The findings' quote fields are null, so the code is taken from the reviewed commit.
export async function reschedule(bookingRefsFiltered: any[], credentialsMap: Map<string, any>, builder: any) {
        bookingRefsFiltered.forEach(async (bookingRef) => {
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
        });
}

export async function cancelRecurring(bookingToDelete: any, updatedBookings: any[], evt: any, apiDeletes: unknown[]) {
          bookingToDelete.user.credentials
            .filter((credential) => credential.type.endsWith("_calendar"))
            .forEach(async (credential) => {
              const calendar = await getCalendar(credential);
              for (const updBooking of updatedBookings) {
                const bookingRef = updBooking.references.find((ref) => ref.type.includes("_calendar"));
                if (bookingRef) {
                  const { uid, externalCalendarId } = bookingRef;
                  const deletedEvent = await calendar?.deleteEvent(uid, evt, externalCalendarId);
                  apiDeletes.push(deletedEvent);
                }
              }
            });
}
